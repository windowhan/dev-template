use std::collections::VecDeque;
use std::ffi::{OsStr, OsString};
use std::fmt;
use std::fs;
use std::io::{self, Read, Write};
use std::path::Path;

const USAGE: &str = "Usage:\n  project-cli summarize <FILE|->\n  project-cli help\n\nUse - to read UTF-8 text from standard input.";

#[derive(Debug)]
pub enum CliError {
    Usage(String),
    Io(io::Error),
}

impl fmt::Display for CliError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Usage(message) => write!(formatter, "{message}\n\n{USAGE}"),
            Self::Io(error) => write!(formatter, "{error}"),
        }
    }
}

impl std::error::Error for CliError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Io(error) => Some(error),
            Self::Usage(_) => None,
        }
    }
}

impl From<io::Error> for CliError {
    fn from(error: io::Error) -> Self {
        Self::Io(error)
    }
}

#[derive(Debug, PartialEq, Eq)]
struct Summary {
    lines: usize,
    words: usize,
    bytes: usize,
}

impl Summary {
    fn from_text(text: &str) -> Self {
        Self {
            lines: text.lines().count(),
            words: text.split_whitespace().count(),
            bytes: text.len(),
        }
    }
}

/// Executes the CLI through the same entry point used by the binary.
///
/// Injected input and output make the full command path testable without a
/// subprocess. Arguments may still contain non-UTF-8 file paths.
pub fn run<I, S, R, W>(args: I, mut input: R, output: &mut W) -> Result<(), CliError>
where
    I: IntoIterator<Item = S>,
    S: Into<OsString>,
    R: Read,
    W: Write,
{
    let mut args: VecDeque<OsString> = args.into_iter().map(Into::into).collect();
    let Some(command) = args.pop_front() else {
        writeln!(output, "{USAGE}")?;
        return Ok(());
    };

    match command.to_str() {
        Some("help" | "--help" | "-h") => {
            require_no_more_args(args)?;
            writeln!(output, "{USAGE}")?;
            Ok(())
        }
        Some("summarize") => {
            let path = args
                .pop_front()
                .ok_or_else(|| CliError::Usage("summarize requires a file path".into()))?;
            require_no_more_args(args)?;

            let text = if path == OsStr::new("-") {
                let mut text = String::new();
                input.read_to_string(&mut text)?;
                text
            } else {
                read_utf8(Path::new(&path))?
            };
            let summary = Summary::from_text(&text);
            writeln!(output, "lines\t{}", summary.lines)?;
            writeln!(output, "words\t{}", summary.words)?;
            writeln!(output, "bytes\t{}", summary.bytes)?;
            Ok(())
        }
        Some(command) => Err(CliError::Usage(format!("unknown command: {command}"))),
        None => Err(CliError::Usage("command must be valid UTF-8".into())),
    }
}

fn require_no_more_args(args: VecDeque<OsString>) -> Result<(), CliError> {
    if args.is_empty() {
        Ok(())
    } else {
        Err(CliError::Usage("too many arguments".into()))
    }
}

fn read_utf8(path: &Path) -> Result<String, CliError> {
    fs::read_to_string(path).map_err(|error| {
        CliError::Io(io::Error::new(
            error.kind(),
            format!("failed to read {}: {error}", path.display()),
        ))
    })
}

#[cfg(test)]
mod tests {
    use super::Summary;

    #[test]
    fn summary_counts_utf8_bytes_separately_from_words() {
        assert_eq!(
            Summary::from_text("hello 한글\nnext\n"),
            Summary {
                lines: 2,
                words: 3,
                bytes: 18,
            }
        );
    }
}
