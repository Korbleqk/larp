//! Replaces functions of the title with functions of ours, before the title
//! runs. So far it replaces none ([`TARGETS`]): this is the groundwork.
//!
//! Off unless `LARP_RECOMP` is `1`, `on`, `true` or `yes`. The variable is
//! temporary. It goes when the native passes this is groundwork for (NAT-001,
//! ADR-0001) are decided on: replacements with their evidence accepted become
//! the default, and those without it are deleted, with this crate if none is
//! left.
//!
//! The functions are replaced all together or not at all:
//!
//! 1. the executable's BLAKE3, then that no two jumps overlap, then every
//!    function's bounds, page protection and first bytes are checked, and the
//!    relays made, with no title byte written ([`Error::Rejected`]);
//! 2. the jumps are written. If one fails, all are taken back
//!    ([`Error::RolledBack`]);
//! 3. if one cannot be taken back, the title must not start
//!    ([`Error::Partial`]).
//!
//! No page is ever made writable and executable at once: a relay page is
//! written read-write and then made read-execute for good, and a title page
//! is read-write only while its jump is written.

use std::ffi::OsStr;

#[cfg(all(windows, target_arch = "x86_64"))]
mod detour;

/// BLAKE3 of the one executable the replacements are for (1.0.2.1).
pub const BUILD: &str = "b99f876b74d4a77f03af5f878223b27bd647b5c35a79d5decd9f716504239e93";

/// The title functions [`apply`] replaces.
pub const TARGETS: &[Target] = &[];

/// A title function to replace.
#[derive(Debug, Clone, Copy)]
pub struct Target {
    pub name: &'static str,
    pub rva: usize,
    /// The function's first bytes, five or more.
    pub signature: &'static [u8],
    /// Address of our function. It has the signature of the one it replaces,
    /// does all its callers rely on, and lives as long as the process.
    ///
    /// It starts with the title's caller's return address at `[rsp]`, but
    /// what it calls sees ours. So one that calls a title function the
    /// replaced one left to by a tail jump must leave by one as well, and any
    /// title function it calls needs its own bytes checked first: nothing
    /// here checks them.
    pub replacement: usize,
}

/// The title's mapped image.
#[derive(Debug, Clone, Copy)]
pub struct Image<'a> {
    /// BLAKE3 of the original executable, hex.
    pub blake3: &'a str,
    pub base: usize,
    /// Bytes mapped from `base` (the header's `SizeOfImage`).
    pub size: usize,
}

/// What [`apply`] did.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Applied {
    /// Not asked for: nothing was looked at.
    Off,
    /// So many functions are replaced: all there are to replace.
    Installed(usize),
}

/// Why nothing was replaced; found before any title byte was written.
#[derive(Debug, Clone, PartialEq, Eq, thiserror::Error)]
pub enum Reject {
    #[error("only for x86-64 Windows")]
    Platform,
    #[error("the executable is not the build the replacements were written for")]
    Build,
    #[error("{name}: +{rva:#x} is outside the image")]
    OutsideImage { name: &'static str, rva: usize },
    #[error("{name}: +{rva:#x} is not executable code")]
    NotCode { name: &'static str, rva: usize },
    #[error("{name}: the code at +{rva:#x} is not the code the replacement was written for")]
    OtherCode { name: &'static str, rva: usize },
    #[error("{name}: too few bytes are known to place a jump over")]
    ShortSignature { name: &'static str },
    #[error("{first} at +{first_rva:#x} and {second} at +{second_rva:#x}: their jumps would overlap")]
    Overlap { first: &'static str, first_rva: usize, second: &'static str, second_rva: usize },
    #[error("{name}: the relay is out of a 32-bit jump's reach")]
    Reach { name: &'static str },
    #[error("no relays: {0}")]
    NoRelays(String),
}

/// Why the replacements are not in place.
#[derive(Debug, thiserror::Error)]
pub enum Error {
    /// Nothing was written.
    #[error(transparent)]
    Rejected(#[from] Reject),
    /// A jump could not be written; every function is as it was.
    #[error("{failed}; every function is as it was")]
    RolledBack { failed: String },
    /// As above, but the functions `left` could not be put back.
    #[error("{failed}; could not be put back: {}", .left.join(", "))]
    Partial { failed: String, left: Vec<&'static str> },
}

impl Error {
    /// Whether the title's code is all as it was, so that it may run.
    pub fn title_unchanged(&self) -> bool {
        !matches!(self, Error::Partial { .. })
    }
}

/// Replaces [`TARGETS`] if `LARP_RECOMP` asks for it. On an error whose
/// [`Error::title_unchanged`] is false the title must not be started.
///
/// # Safety
/// `image` is the mapped image of the executable whose hash it carries, stays
/// mapped for the life of the process, and no thread runs its code yet.
pub unsafe fn apply(image: Image<'_>) -> Result<Applied, Error> {
    let on = asked(std::env::var_os("LARP_RECOMP").as_deref());
    // SAFETY: forwarded from the caller; `TARGETS` is of `BUILD`.
    unsafe { apply_if(on, image, TARGETS) }
}

/// # Safety
/// When `on`, as [`apply`], and each of `targets` is as [`Target`] says.
unsafe fn apply_if(on: bool, image: Image<'_>, targets: &[Target]) -> Result<Applied, Error> {
    if !on {
        return Ok(Applied::Off);
    }
    if !image.blake3.eq_ignore_ascii_case(BUILD) {
        return Err(Reject::Build.into());
    }
    // SAFETY: forwarded from the caller; the build was checked.
    unsafe { install(image, targets) }?;
    Ok(Applied::Installed(targets.len()))
}

#[cfg(all(windows, target_arch = "x86_64"))]
use detour::install;

#[cfg(not(all(windows, target_arch = "x86_64")))]
unsafe fn install(_: Image<'_>, _: &[Target]) -> Result<(), Error> {
    Err(Reject::Platform.into())
}

/// Stricter than `larp_core::switch`, which reads an unknown word as on: only
/// the four words turn this experiment on.
fn asked(value: Option<&OsStr>) -> bool {
    value
        .and_then(OsStr::to_str)
        .is_some_and(|v| ["1", "on", "true", "yes"].iter().any(|on| v.trim().eq_ignore_ascii_case(on)))
}

#[cfg(test)]
mod tests {
    use super::*;

    /// An image nothing may read: there is none at its address.
    const NO_IMAGE: Image<'static> = Image { blake3: BUILD, base: 0, size: 0 };
    const TARGET: Target = Target { name: "a", rva: 0, signature: &[0; 5], replacement: 0 };

    #[test]
    fn off_unless_asked_for_in_so_many_words() {
        assert!(!asked(None));
        for off in ["", " ", "0", "off", "false", "no", "2", "onn", "enable"] {
            assert!(!asked(Some(OsStr::new(off))), "{off:?}");
        }
        for on in ["1", "on", "TRUE", "Yes", "1 "] {
            assert!(asked(Some(OsStr::new(on))), "{on:?}");
        }
    }

    #[test]
    fn off_does_not_look_at_the_image() {
        // SAFETY: off, so the image is not touched.
        assert_eq!(unsafe { apply_if(false, NO_IMAGE, &[TARGET]) }.unwrap(), Applied::Off);
    }

    #[test]
    fn another_build_is_rejected_before_the_image_is_looked_at() {
        for blake3 in ["", &BUILD[..16], &"0".repeat(64)] {
            // SAFETY: rejected by the hash, so the image is not touched.
            let refused = unsafe { apply_if(true, Image { blake3, ..NO_IMAGE }, &[TARGET]) }.unwrap_err();
            assert!(matches!(refused, Error::Rejected(Reject::Build)), "{refused}");
            assert!(refused.title_unchanged());
        }
    }

    #[test]
    fn only_a_partial_install_keeps_the_title_from_starting() {
        assert!(Error::RolledBack { failed: String::new() }.title_unchanged());
        let partial = Error::Partial { failed: "b: refused".into(), left: vec!["b", "a"] };
        assert!(!partial.title_unchanged());
        assert_eq!(partial.to_string(), "b: refused; could not be put back: b, a");
    }
}
