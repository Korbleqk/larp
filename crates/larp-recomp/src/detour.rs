//! Jumps over title functions, placed together or not at all.
//!
//! ```text
//! function:  jmp relay                    ; E9 rel32, over its first 5 bytes
//! relay:     jmp [rip+0]; <replacement>   ; FF 25 00000000, imm64
//! ```
//!
//! Neither jump touches a register, the flags or the stack. The replacement
//! starts as if the title's caller had called it: the arguments where the
//! Windows x64 ABI puts them, the caller's return address at `[rsp]`. A stack
//! walk or an unwind goes from the replacement's own unwind data straight to
//! the title's caller; one that catches a thread on the relay reads it as a
//! leaf, which it is. What is left of the function is never run again.
//!
//! This is apart from `larp_loader::replace`, which places one jump, leaves
//! taking it back to the caller, and does not say when a page's protection
//! could not be put back.

use std::ffi::c_void;
use std::io;

use windows_sys::Win32::System::Diagnostics::Debug::FlushInstructionCache;
use windows_sys::Win32::System::Memory::{
    MEM_COMMIT, MEMORY_BASIC_INFORMATION, PAGE_EXECUTE_READ, PAGE_EXECUTE_READWRITE, PAGE_EXECUTE_WRITECOPY,
    PAGE_READWRITE, VirtualProtect, VirtualQuery,
};
use windows_sys::Win32::System::Threading::GetCurrentProcess;

use crate::{Error, Image, Reject, Target};

const JUMP_LEN: usize = 5;
const RELAY_LEN: usize = 14;
/// One relay's room in a relay page.
const RELAY_SLOT: usize = 16;
const PAGE: usize = 0x1000;

/// A checked jump, ready to be written.
struct Detour {
    name: &'static str,
    at: usize,
    original: [u8; JUMP_LEN],
    jump: [u8; JUMP_LEN],
}

/// `jmp rel32` at `from` to `to`; `None` if that is out of its reach.
fn jump(from: usize, to: usize) -> Option<[u8; JUMP_LEN]> {
    let rel = i32::try_from(to as i128 - (from as i128 + JUMP_LEN as i128)).ok()?;
    let mut code = [0xE9; JUMP_LEN];
    code[1..].copy_from_slice(&rel.to_le_bytes());
    Some(code)
}

/// `jmp [rip+0]`, followed by the address.
fn relay(to: usize) -> [u8; RELAY_LEN] {
    let mut code = [0; RELAY_LEN];
    code[..2].copy_from_slice(&[0xFF, 0x25]);
    code[6..].copy_from_slice(&(to as u64).to_le_bytes());
    code
}

/// Whether all `len` bytes at `at` are committed pages that can be read and
/// executed.
fn is_code(at: usize, len: usize) -> bool {
    let Some(end) = at.checked_add(len) else { return false };
    let mut from = at;
    while from < end {
        // SAFETY: a plain structure of integers and pointers.
        let mut info: MEMORY_BASIC_INFORMATION = unsafe { std::mem::zeroed() };
        // SAFETY: any address may be asked about; `info` is as large as said.
        let got =
            unsafe { VirtualQuery(from as *const c_void, &mut info, size_of::<MEMORY_BASIC_INFORMATION>()) };
        let executable =
            matches!(info.Protect, PAGE_EXECUTE_READ | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY);
        if got == 0 || info.State != MEM_COMMIT || !executable {
            return false;
        }
        from = info.BaseAddress as usize + info.RegionSize;
    }
    true
}

/// The address of the `len` bytes of code at `rva`, if the image has them.
fn code(image: Image<'_>, name: &'static str, rva: usize, len: usize) -> Result<usize, Reject> {
    let end = rva
        .checked_add(len)
        .filter(|&end| end <= image.size)
        .and_then(|end| image.base.checked_add(end))
        .ok_or(Reject::OutsideImage { name, rva })?;
    let at = end - len;
    if is_code(at, len) { Ok(at) } else { Err(Reject::NotCode { name, rva }) }
}

/// Checks that the function is there as it was known to be; its address.
fn verify(image: Image<'_>, target: &Target) -> Result<usize, Reject> {
    let &Target { name, rva, signature, .. } = target;
    if signature.len() < JUMP_LEN {
        return Err(Reject::ShortSignature { name });
    }
    let at = code(image, name, rva, signature.len())?;
    // SAFETY: `code` found these bytes committed and readable.
    let live = unsafe { std::slice::from_raw_parts(at as *const u8, signature.len()) };
    if live == signature { Ok(at) } else { Err(Reject::OtherCode { name, rva }) }
}

/// Makes the relays of `targets`, near `base`; the address of the first.
fn relays(base: usize, targets: &[Target]) -> Result<usize, Reject> {
    if targets.len() * RELAY_SLOT > PAGE {
        return Err(Reject::NoRelays("too many for one page".into()));
    }
    let page = larp_loader::near_data(base, PAGE).map_err(|e| Reject::NoRelays(e.to_string()))?;
    for (i, target) in targets.iter().enumerate() {
        let code = relay(target.replacement);
        // SAFETY: a fresh read-write page of ours with room for the slot.
        unsafe { std::ptr::copy_nonoverlapping(code.as_ptr(), (page + i * RELAY_SLOT) as *mut u8, code.len()) };
    }
    // SAFETY: our page, which nothing runs or writes to now.
    unsafe {
        protect(page, PAGE, PAGE_EXECUTE_READ).map_err(|e| Reject::NoRelays(e.to_string()))?;
        FlushInstructionCache(GetCurrentProcess(), page as *const c_void, PAGE);
    }
    Ok(page)
}

/// Checks that no jump would be written over any byte of another: each is
/// checked against the title's bytes alone, so nothing later would notice.
fn check_apart(targets: &[Target]) -> Result<(), Reject> {
    for (i, first) in targets.iter().enumerate() {
        for second in &targets[i + 1..] {
            if first.rva.abs_diff(second.rva) < JUMP_LEN {
                return Err(Reject::Overlap {
                    first: first.name,
                    first_rva: first.rva,
                    second: second.name,
                    second_rva: second.rva,
                });
            }
        }
    }
    Ok(())
}

/// Checks every function, then makes the relays and works out the jumps.
/// Writes no title byte.
fn plan(image: Image<'_>, targets: &[Target]) -> Result<Vec<Detour>, Reject> {
    check_apart(targets)?;
    let at = targets.iter().map(|target| verify(image, target)).collect::<Result<Vec<_>, _>>()?;
    let page = relays(image.base, targets)?;
    let detour = |(i, target): (usize, &Target)| -> Result<Detour, Reject> {
        let name = target.name;
        let jump = jump(at[i], page + i * RELAY_SLOT).ok_or(Reject::Reach { name })?;
        let mut original = [0; JUMP_LEN];
        original.copy_from_slice(&target.signature[..JUMP_LEN]);
        Ok(Detour { name, at: at[i], original, jump })
    };
    targets.iter().enumerate().map(detour).collect()
}

/// Where the jumps are written: the title's code, or a test's.
trait CodeMemory {
    /// Whether the bytes at `at` are `bytes`, and can be executed.
    ///
    /// # Safety
    /// `at` is in the image, which is mapped.
    unsafe fn holds(&self, at: usize, bytes: &[u8; JUMP_LEN]) -> bool;

    /// Writes `bytes` at `at`. After an error they may or may not be there.
    ///
    /// # Safety
    /// `at` is code of the image, which is mapped, and no thread runs it.
    unsafe fn write(&mut self, at: usize, bytes: &[u8; JUMP_LEN]) -> io::Result<()>;
}

struct TitleCode;

impl CodeMemory for TitleCode {
    unsafe fn holds(&self, at: usize, bytes: &[u8; JUMP_LEN]) -> bool {
        // SAFETY: read only once found committed and readable.
        is_code(at, JUMP_LEN) && unsafe { std::slice::from_raw_parts(at as *const u8, JUMP_LEN) } == bytes
    }

    unsafe fn write(&mut self, at: usize, bytes: &[u8; JUMP_LEN]) -> io::Result<()> {
        // SAFETY: the image's code by the contract, which no thread runs, so
        // it need not be executable while it is written.
        unsafe {
            let before = protect(at, JUMP_LEN, PAGE_READWRITE)?;
            std::ptr::copy_nonoverlapping(bytes.as_ptr(), at as *mut u8, JUMP_LEN);
            let restored = protect(at, JUMP_LEN, before);
            FlushInstructionCache(GetCurrentProcess(), at as *const c_void, JUMP_LEN);
            restored.map(drop)
        }
    }
}

/// Changes the protection of the pages of `len` bytes at `at`; what it was.
///
/// # Safety
/// Nothing uses those pages in a way `protection` forbids.
unsafe fn protect(at: usize, len: usize, protection: u32) -> io::Result<u32> {
    let mut before = 0;
    // SAFETY: by the contract.
    if unsafe { VirtualProtect(at as *const c_void, len, protection, &mut before) } == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(before)
}

/// Writes every jump. If one fails, all written are taken back.
///
/// # Safety
/// Each detour's `at` is code of the mapped image that no thread runs.
unsafe fn commit(detours: &[Detour], code: &mut impl CodeMemory) -> Result<(), Error> {
    for (i, detour) in detours.iter().enumerate() {
        // SAFETY: by the contract.
        let Err(why) = (unsafe { code.write(detour.at, &detour.jump) }) else { continue };
        let failed = format!("{}: the jump could not be written ({why})", detour.name);
        let mut left = Vec::new();
        // The failed one too: its bytes may have been written.
        for back in detours[..=i].iter().rev() {
            // SAFETY: by the contract.
            unsafe {
                if !code.holds(back.at, &back.original) {
                    if let Err(why) = code.write(back.at, &back.original) {
                        tracing::error!("recomp: {}: not put back: {why}", back.name);
                    }
                    if !code.holds(back.at, &back.original) {
                        left.push(back.name);
                    }
                }
            }
        }
        return Err(if left.is_empty() { Error::RolledBack { failed } } else { Error::Partial { failed, left } });
    }
    Ok(())
}

/// Replaces every one of `targets`, or none ([`Error`] says which failed).
///
/// # Safety
/// `image` is mapped for the life of the process and no thread runs its code
/// yet. Each target's `replacement` is as [`Target`] says.
pub(crate) unsafe fn install(image: Image<'_>, targets: &[Target]) -> Result<(), Error> {
    if targets.is_empty() {
        return Ok(());
    }
    let detours = plan(image, targets)?;
    // SAFETY: every `at` was found to be code of the image, and by the contract.
    unsafe { commit(&detours, &mut TitleCode) }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Applied, BUILD, apply_if};
    use windows_sys::Win32::System::Memory::{MEM_RELEASE, MEM_RESERVE, VirtualAlloc, VirtualFree};

    const A: usize = 0x1000;
    const B: usize = 0x2000;
    const SIZE: usize = 0x3000;
    /// sub rsp, 28h; xor eax, eax; add rsp, 28h; ret
    const FUNCTION: &[u8] = &[0x48, 0x83, 0xEC, 0x28, 0x31, 0xC0, 0x48, 0x83, 0xC4, 0x28, 0xC3];

    type Six = extern "win64" fn(u64, u64, u64, u64, u64, u64) -> u64;

    extern "win64" fn mixed(a: u64, b: u64, c: u64, d: u64, e: u64, f: u64) -> u64 {
        [a, b, c, d, e, f].into_iter().fold(0, |sum: u64, n| sum.wrapping_mul(31).wrapping_add(n))
    }

    /// Read-execute memory that stands in for a title's image.
    struct TestImage {
        base: usize,
        size: usize,
    }

    impl TestImage {
        /// `size` zeroed bytes with each of `parts` at its offset.
        fn new(size: usize, parts: &[(usize, &[u8])]) -> Self {
            // SAFETY: a fresh allocation, written inside its bounds.
            unsafe {
                let base = VirtualAlloc(std::ptr::null(), size, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE) as usize;
                assert_ne!(base, 0);
                for (rva, bytes) in parts {
                    assert!(rva + bytes.len() <= size);
                    std::ptr::copy_nonoverlapping(bytes.as_ptr(), (base + rva) as *mut u8, bytes.len());
                }
                protect(base, size, PAGE_EXECUTE_READ).unwrap();
                Self { base, size }
            }
        }

        fn image(&self) -> Image<'static> {
            Image { blake3: BUILD, base: self.base, size: self.size }
        }

        fn at(&self, rva: usize) -> usize {
            self.base + rva
        }

        fn bytes(&self, rva: usize, len: usize) -> Vec<u8> {
            assert!(rva + len <= self.size);
            // SAFETY: inside the allocation, which is readable.
            unsafe { std::slice::from_raw_parts((self.base + rva) as *const u8, len) }.to_vec()
        }
    }

    impl Drop for TestImage {
        fn drop(&mut self) {
            // SAFETY: the allocation of `new`, no longer used.
            unsafe { VirtualFree(self.base as *mut c_void, 0, MEM_RELEASE) };
        }
    }

    fn image() -> TestImage {
        TestImage::new(SIZE, &[(A, FUNCTION), (B, FUNCTION)])
    }

    fn target(name: &'static str, rva: usize) -> Target {
        Target { name, rva, signature: FUNCTION, replacement: mixed as *const () as usize }
    }

    fn both() -> [Target; 2] {
        [target("a", A), target("b", B)]
    }

    fn protection(at: usize) -> u32 {
        // SAFETY: as in `is_code`.
        unsafe {
            let mut info: MEMORY_BASIC_INFORMATION = std::mem::zeroed();
            assert_ne!(VirtualQuery(at as *const c_void, &mut info, size_of::<MEMORY_BASIC_INFORMATION>()), 0);
            info.Protect
        }
    }

    /// Calls the function at `rva` with six arguments.
    fn call(image: &TestImage, rva: usize) -> u64 {
        // SAFETY: the test's function, or `mixed` in its place.
        let function: Six = unsafe { std::mem::transmute(image.at(rva)) };
        function(u64::MAX, 2, 0x8000_0000_0000_0000, 4, 5, u64::from(u32::MAX))
    }

    fn mixed_result() -> u64 {
        mixed(u64::MAX, 2, 0x8000_0000_0000_0000, 4, 5, u64::from(u32::MAX))
    }

    #[test]
    fn jumps_are_encoded_from_their_own_end() {
        assert_eq!(jump(0x1000, 0x2000), Some([0xE9, 0xFB, 0x0F, 0, 0]));
        assert_eq!(jump(0x1000, 0x1005), Some([0xE9, 0, 0, 0, 0]));
        assert_eq!(jump(0x2000, 0x1000), Some([0xE9, 0xFB, 0xEF, 0xFF, 0xFF]));
    }

    #[test]
    fn jumps_out_of_reach_are_refused_at_both_ends() {
        let from = 0x7FF6_8000_0000usize;
        let next = from + JUMP_LEN;
        assert_eq!(jump(from, next + 0x7FFF_FFFF), Some([0xE9, 0xFF, 0xFF, 0xFF, 0x7F]));
        assert_eq!(jump(from, next + 0x8000_0000), None);
        assert_eq!(jump(from, next - 0x8000_0000), Some([0xE9, 0, 0, 0, 0x80]));
        assert_eq!(jump(from, next - 0x8000_0001), None);
        assert_eq!(jump(0, usize::MAX), None);
        assert_eq!(jump(usize::MAX, 0), None);
    }

    #[test]
    fn a_relay_jumps_to_the_address_after_it() {
        assert_eq!(relay(0x1122_3344_5566_7788)[..], [0xFF, 0x25, 0, 0, 0, 0, 0x88, 0x77, 0x66, 0x55, 0x44, 0x33, 0x22, 0x11]);
    }

    #[test]
    fn a_target_outside_the_image_is_refused_and_not_read() {
        // Nothing is mapped there: reading it would end the test.
        let image = Image { blake3: "", base: 0x1000, size: SIZE };
        for rva in [SIZE - FUNCTION.len() + 1, SIZE, usize::MAX] {
            assert_eq!(verify(image, &target("a", rva)), Err(Reject::OutsideImage { name: "a", rva }));
        }
        // Inside its bounds, but still not mapped.
        assert_eq!(verify(image, &target("a", 0)), Err(Reject::NotCode { name: "a", rva: 0 }));
        // The sum passes the end of the address space.
        let image = Image { base: usize::MAX - 8, ..image };
        assert_eq!(verify(image, &target("a", 0)), Err(Reject::OutsideImage { name: "a", rva: 0 }));
    }

    #[test]
    fn a_target_in_data_is_refused() {
        let data = FUNCTION.to_vec();
        let image = Image { blake3: "", base: data.as_ptr() as usize, size: data.len() };
        assert_eq!(verify(image, &target("a", 0)), Err(Reject::NotCode { name: "a", rva: 0 }));
    }

    #[test]
    fn other_code_is_refused_by_any_byte_of_the_signature() {
        let image = image();
        let last = FUNCTION.len() - 1;
        for byte in [0, JUMP_LEN, last] {
            let mut other = FUNCTION.to_vec();
            other[byte] ^= 1;
            let wrong = Target { signature: other.leak(), ..target("a", A) };
            assert_eq!(verify(image.image(), &wrong), Err(Reject::OtherCode { name: "a", rva: A }), "byte {byte}");
        }
        let short = Target { signature: &FUNCTION[..JUMP_LEN - 1], ..target("a", A) };
        assert_eq!(verify(image.image(), &short), Err(Reject::ShortSignature { name: "a" }));
        assert_eq!(verify(image.image(), &target("a", A)), Ok(image.at(A)));
    }

    #[test]
    fn nothing_is_written_unless_every_target_is_right() {
        let image = image();
        let before = image.bytes(0, SIZE);
        let wrong = [target("a", A), target("b", B + 1)];
        // SAFETY: the test's own memory, which nothing runs.
        let refused = unsafe { install(image.image(), &wrong) }.unwrap_err();
        assert!(matches!(refused, Error::Rejected(Reject::OtherCode { name: "b", .. })), "{refused}");
        assert!(refused.title_unchanged());
        assert_eq!(image.bytes(0, SIZE), before);
        assert_eq!(call(&image, A), 0);
    }

    /// `A` and the bytes `distance` into it, which are there as well.
    fn close(distance: usize) -> [Target; 2] {
        let signature = &FUNCTION[distance..];
        [target("a", A), Target { signature, ..target("close", A + distance) }]
    }

    #[test]
    fn jumps_that_overlap_are_refused_in_either_order() {
        for distance in 0..JUMP_LEN {
            let [a, near] = close(distance);
            let b = target("b", B);
            // Next to each other in the list, and with another between.
            for targets in [vec![a, near], vec![near, a], vec![a, b, near], vec![near, b, a]] {
                let image = image();
                let before = image.bytes(0, SIZE);
                // Each by itself is right: only the two together are not.
                for target in &targets {
                    assert!(verify(image.image(), target).is_ok());
                }
                // SAFETY: the test's own memory, which nothing runs.
                let refused = unsafe { install(image.image(), &targets) }.unwrap_err();
                let (first, second) = (targets[0], targets[targets.len() - 1]);
                assert!(
                    matches!(&refused, Error::Rejected(why) if *why == Reject::Overlap {
                        first: first.name,
                        first_rva: first.rva,
                        second: second.name,
                        second_rva: second.rva,
                    }),
                    "{distance}: {refused}"
                );
                assert!(refused.title_unchanged());
                assert_eq!(image.bytes(0, SIZE), before);
                for rva in [A, B] {
                    assert_eq!(protection(image.at(rva)), PAGE_EXECUTE_READ);
                    assert_eq!(call(&image, rva), 0);
                }
            }
        }
    }

    #[test]
    fn overlap_is_found_before_the_image_is_looked_at() {
        // Nothing is mapped there, so looking would refuse it as `NotCode`.
        let image = Image { blake3: "", base: 0x1000, size: SIZE };
        assert!(matches!(plan(image, &close(0)), Err(Reject::Overlap { .. })));
        // At the end of the address space, where an interval's end overflows.
        let [first, second] = [target("a", usize::MAX), target("b", usize::MAX - 4)];
        assert!(matches!(plan(image, &[first, second]), Err(Reject::Overlap { .. })));
    }

    #[test]
    fn jumps_side_by_side_are_both_installed() {
        let [a, next] = close(JUMP_LEN);
        for targets in [[a, next], [next, a]] {
            let image = image();
            // SAFETY: the test's own memory, which nothing runs.
            unsafe { install(image.image(), &targets) }.unwrap();
            for rva in [A, A + JUMP_LEN] {
                assert_eq!(call(&image, rva), mixed_result());
            }
        }
    }

    #[test]
    fn an_installed_function_gets_its_callers_arguments_and_returns_to_it() {
        let image = image();
        assert_eq!(call(&image, A), 0);
        // SAFETY: the test's own memory, which nothing runs; `mixed` has the signature.
        unsafe { install(image.image(), &both()) }.unwrap();
        for rva in [A, B] {
            assert_eq!(call(&image, rva), mixed_result());
        }
        // A second time the code is no longer the code it was written for.
        // SAFETY: as above.
        let refused = unsafe { install(image.image(), &both()) }.unwrap_err();
        assert!(matches!(refused, Error::Rejected(Reject::OtherCode { name: "a", .. })), "{refused}");
    }

    /// The title's caller's side of a call, in machine code: what a Rust caller
    /// could not see a jump change.
    #[test]
    fn a_replacement_sees_its_callers_return_address_stack_and_registers() {
        const CALLER: usize = 0x2100;
        const THERE: usize = 0x2200;
        // Calls A with 1, 2 and 4 in registers that hold no argument, and in
        // rdx what rsp will be at the function's entry.
        let mut caller = vec![
            0x48, 0x83, 0xEC, 0x28, // sub rsp, 28h
            0xB8, 1, 0, 0, 0, // mov eax, 1
            0x41, 0xBA, 2, 0, 0, 0, // mov r10d, 2
            0x41, 0xBB, 4, 0, 0, 0, // mov r11d, 4
            0x48, 0x8D, 0x54, 0x24, 0xF8, // lea rdx, [rsp-8]
            0xE8, // call A
        ];
        let returns_to = CALLER + caller.len() + 4;
        caller.extend((A as i32 - returns_to as i32).to_le_bytes());
        caller.extend([0x48, 0x83, 0xC4, 0x28, 0xC3]); // add rsp, 28h; ret

        let through_the_jump = |replacement: &[u8]| {
            let image = TestImage::new(SIZE, &[(A, FUNCTION), (CALLER, &caller), (THERE, replacement)]);
            let target = Target { replacement: image.at(THERE), ..target("a", A) };
            // SAFETY: the test's own memory, which nothing runs.
            unsafe { install(image.image(), &[target]) }.unwrap();
            // SAFETY: `caller`, which takes no argument.
            let call: extern "win64" fn() -> usize = unsafe { std::mem::transmute(image.at(CALLER)) };
            (call(), image.at(returns_to))
        };
        // mov rax, [rsp]; ret
        let (seen, expected) = through_the_jump(&[0x48, 0x8B, 0x04, 0x24, 0xC3]);
        assert_eq!(seen, expected, "the return address is the caller's");
        // add rax, r10; add rax, r11; sub rdx, rsp; add rax, rdx; ret
        let (seen, _) =
            through_the_jump(&[0x4C, 0x01, 0xD0, 0x4C, 0x01, 0xD8, 0x48, 0x29, 0xE2, 0x48, 0x01, 0xD0, 0xC3]);
        assert_eq!(seen, 1 + 2 + 4, "registers and stack pointer are the caller's");
    }

    #[test]
    fn it_is_installed_only_when_on_and_for_the_build() {
        let image = image();
        let before = image.bytes(0, SIZE);
        // SAFETY: the test's own memory, which nothing runs.
        unsafe {
            assert_eq!(apply_if(false, image.image(), &both()).unwrap(), Applied::Off);
            let other = Image { blake3: "another", ..image.image() };
            assert!(matches!(apply_if(true, other, &both()), Err(Error::Rejected(Reject::Build))));
            assert_eq!(apply_if(true, image.image(), crate::TARGETS).unwrap(), Applied::Installed(0));
            assert_eq!(image.bytes(0, SIZE), before);
            assert_eq!(apply_if(true, image.image(), &both()).unwrap(), Applied::Installed(2));
        }
        assert_eq!(call(&image, A), mixed_result());
    }

    #[test]
    fn no_page_is_left_writable() {
        let image = image();
        // SAFETY: the test's own memory, which nothing runs.
        unsafe { install(image.image(), &both()) }.unwrap();
        for rva in [A, B] {
            let at = image.at(rva);
            let code = image.bytes(rva, JUMP_LEN);
            assert_eq!(code[0], 0xE9);
            let rel = i32::from_le_bytes(code[1..].try_into().unwrap());
            let relay = (at + JUMP_LEN).wrapping_add_signed(rel as isize);
            assert_eq!(protection(at), PAGE_EXECUTE_READ);
            assert_eq!(protection(relay), PAGE_EXECUTE_READ);
        }
    }

    #[test]
    fn an_unwind_passes_from_the_replacement_to_its_caller() {
        unsafe extern "win64-unwind" fn unwinds(code: u64) -> u64 {
            std::panic::resume_unwind(Box::new(code))
        }
        let image = image();
        let target = Target { replacement: unwinds as *const () as usize, ..target("a", A) };
        // SAFETY: the test's own memory, which nothing runs.
        unsafe { install(image.image(), &[target]) }.unwrap();
        // SAFETY: `unwinds`, through the jump.
        let caught = std::panic::catch_unwind(|| unsafe {
            let function: unsafe extern "win64-unwind" fn(u64) -> u64 = std::mem::transmute(image.at(A));
            function(7)
        });
        assert_eq!(caught.unwrap_err().downcast_ref::<u64>(), Some(&7));
    }

    /// The test's code, except that the jump to `at` fails: before its bytes
    /// are written, or after. `stuck`: putting it back fails as well.
    struct Failing {
        at: usize,
        after_writing: bool,
        stuck: bool,
    }

    impl CodeMemory for Failing {
        unsafe fn holds(&self, at: usize, bytes: &[u8; JUMP_LEN]) -> bool {
            // SAFETY: forwarded.
            unsafe { TitleCode.holds(at, bytes) }
        }

        unsafe fn write(&mut self, at: usize, bytes: &[u8; JUMP_LEN]) -> io::Result<()> {
            let is_jump = bytes[0] == 0xE9;
            let fails = at == self.at && (is_jump || self.stuck);
            if !fails || (is_jump && self.after_writing) {
                // SAFETY: forwarded.
                unsafe { TitleCode.write(at, bytes) }?;
            }
            if fails { Err(io::Error::other("refused")) } else { Ok(()) }
        }
    }

    #[test]
    fn a_failed_install_puts_every_function_back() {
        for (rva, after_writing) in [(A, false), (A, true), (B, false), (B, true)] {
            let image = image();
            let before = image.bytes(0, SIZE);
            let detours = plan(image.image(), &both()).unwrap();
            let mut code = Failing { at: image.at(rva), after_writing, stuck: false };
            // SAFETY: the test's own memory, which nothing runs.
            let failed = unsafe { commit(&detours, &mut code) }.unwrap_err();
            assert!(matches!(failed, Error::RolledBack { .. }), "{failed}");
            assert!(failed.title_unchanged());
            assert_eq!(image.bytes(0, SIZE), before);
            for rva in [A, B] {
                assert_eq!(protection(image.at(rva)), PAGE_EXECUTE_READ);
                assert_eq!(call(&image, rva), 0);
            }
        }
    }

    #[test]
    fn a_function_that_cannot_be_put_back_is_named_and_the_others_are_put_back() {
        let image = image();
        let detours = plan(image.image(), &both()).unwrap();
        let mut code = Failing { at: image.at(B), after_writing: true, stuck: true };
        // SAFETY: the test's own memory, which nothing runs.
        let failed = unsafe { commit(&detours, &mut code) }.unwrap_err();
        assert!(!failed.title_unchanged());
        assert!(matches!(&failed, Error::Partial { left, .. } if left[..] == ["b"]), "{failed}");
        assert_eq!(image.bytes(A, FUNCTION.len()), FUNCTION);
        assert_ne!(image.bytes(B, FUNCTION.len()), FUNCTION);
    }

    #[test]
    fn memory_that_cannot_be_made_writable_is_an_error() {
        // Page 0 is never mapped.
        // SAFETY: nothing is there to be changed.
        assert!(unsafe { TitleCode.write(0x10, &[0; JUMP_LEN]) }.is_err());
        assert!(!unsafe { TitleCode.holds(0x10, &[0; JUMP_LEN]) });
    }
}
