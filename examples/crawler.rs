//! Run from the Visceral checkout. See docs/crawler.md for Cargo setup.
use serde::Deserialize;
use std::error::Error;
use std::io::{self, Read, Write};
use std::process::{Command, Stdio};

const MAX_BYTES: usize = 32 << 20;

#[derive(Deserialize)]
struct Document {
    pages: Vec<String>,
}

fn extract_pages(pdf: &[u8]) -> Result<Vec<String>, Box<dyn Error>> {
    if pdf.len() > MAX_BYTES {
        return Err("PDF exceeds 32 MiB".into());
    }
    let mut child = Command::new("python3.12")
        .args(["-IS", "examples/crawler.py"])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()?;

    // Close the pipe before waiting. Reap the child even if writing failed.
    let sent = child.stdin.take().expect("piped stdin").write_all(pdf);
    let output = child.wait_with_output()?;
    sent?;
    if !output.status.success() {
        return Err("PDF extraction failed".into());
    }
    let document: Document = serde_json::from_slice(&output.stdout)?;
    Ok(document.pages)
}

fn main() -> Result<(), Box<dyn Error>> {
    let mut body = Vec::new();
    io::stdin()
        .take((MAX_BYTES + 1) as u64)
        .read_to_end(&mut body)?;
    for (index, text) in extract_pages(&body)?.iter().enumerate() {
        println!("{} {}", index + 1, text);
    }
    Ok(())
}
