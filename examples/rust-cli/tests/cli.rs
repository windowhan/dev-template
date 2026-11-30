use std::ffi::OsString;
use std::io::Cursor;

#[test]
fn public_entrypoint_summarizes_standard_input() {
    let args = [OsString::from("summarize"), OsString::from("-")];
    let mut output = Vec::new();

    project_cli::run(args, Cursor::new("one two\nthree\n"), &mut output).unwrap();

    assert_eq!(
        String::from_utf8(output).unwrap(),
        "lines\t2\nwords\t3\nbytes\t14\n"
    );
}

#[test]
fn public_entrypoint_rejects_unknown_commands() {
    let error = project_cli::run(["missing"], Cursor::new([]), &mut Vec::new()).unwrap_err();

    assert!(error.to_string().contains("unknown command: missing"));
    assert!(error.to_string().contains("Usage:"));
}
