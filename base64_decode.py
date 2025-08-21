#!/usr/bin/env python3
"""
Base64 decoder CLI.

Features:
- Decode from a string, file, or stdin
- Support for URL-safe Base64
- Optional auto-fix for missing padding
- Optionally ignore non-Base64 characters ("garbage")
- Write decoded bytes to a file or stdout
- Text mode to print decoded bytes as text with a chosen encoding

Examples:
  Decode a Base64 string and print bytes to stdout:
    python3 base64_decode.py --string SGVsbG8=

  Decode a Base64 string and print as text (UTF-8):
    python3 base64_decode.py -s SGVsbG8sIOS4lueVjCE= --text

  Decode from a file and write to output file:
    python3 base64_decode.py -i encoded.txt -o decoded.bin

  Decode URL-safe Base64 reading from stdin:
    cat token.txt | python3 base64_decode.py --urlsafe --text
"""

import argparse
import base64
import re
import sys
from typing import Tuple


def read_input_bytes(args: argparse.Namespace) -> Tuple[bytes, str]:
    """Read input Base64 data as bytes from string, file, or stdin.

    Returns a tuple of (data_bytes, source_desc) for diagnostics.
    """
    if args.string is not None:
        return args.string.encode("utf-8"), "--string"
    if args.input is not None:
        try:
            with open(args.input, "rb") as f:
                return f.read(), args.input
        except FileNotFoundError:
            print(f"Error: input file not found: {args.input}", file=sys.stderr)
            sys.exit(2)
        except OSError as exc:
            print(f"Error: failed to read input file {args.input}: {exc}", file=sys.stderr)
            sys.exit(2)
    # Fallback: read stdin
    try:
        data = sys.stdin.buffer.read()
    except Exception as exc:  # pragma: no cover
        print(f"Error: failed to read from stdin: {exc}", file=sys.stderr)
        sys.exit(2)
    return data, "stdin"


essential_b64_pattern = re.compile(rb"[^A-Za-z0-9+/=]")
essential_b64_urlsafe_pattern = re.compile(rb"[^A-Za-z0-9\-_=]")


def clean_and_fix_padding(data: bytes, urlsafe: bool, ignore_garbage: bool, fix_padding: bool) -> bytes:
    """Optionally strip non-Base64 chars and fix padding."""
    if ignore_garbage:
        pattern = essential_b64_urlsafe_pattern if urlsafe else essential_b64_pattern
        data = pattern.sub(b"", data)
    else:
        # Always remove ASCII whitespace before decoding
        data = re.sub(rb"\s+", b"", data)

    if not fix_padding:
        return data

    remainder = len(data) % 4
    if remainder == 0:
        return data
    if remainder == 2:
        return data + b"=="
    if remainder == 3:
        return data + b"="
    # remainder == 1 cannot be fixed by padding alone; leave as-is and let decoder error
    return data


def decode_base64(data: bytes, urlsafe: bool, validate: bool) -> bytes:
    try:
        if urlsafe:
            # urlsafe_b64decode ignores whitespace, but we already cleaned it.
            return base64.urlsafe_b64decode(data)
        # validate=True enforces alphabet; with False, non-base64 may slip if not cleaned
        return base64.b64decode(data, validate=validate)
    except (base64.binascii.Error, ValueError) as exc:
        raise ValueError(f"Invalid Base64 input: {exc}") from exc


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Decode Base64 from string, file, or stdin.")

    src = parser.add_mutually_exclusive_group()
    src.add_argument("-s", "--string", help="Base64 input as a string")
    src.add_argument("-i", "--input", help="Path to file containing Base64 input")

    parser.add_argument(
        "-o",
        "--output",
        help="Write decoded bytes to this file instead of stdout",
    )
    parser.add_argument(
        "--urlsafe",
        action="store_true",
        help="Treat input as URL-safe Base64 (uses -_ instead of +/)",
    )
    parser.add_argument(
        "--ignore-garbage",
        action="store_true",
        help="Remove any non-Base64 characters before decoding",
    )
    parser.add_argument(
        "--no-fix-padding",
        dest="fix_padding",
        action="store_false",
        help="Do not auto-fix missing Base64 padding",
    )
    parser.set_defaults(fix_padding=True)

    text_group = parser.add_argument_group("text output")
    text_group.add_argument(
        "--text",
        action="store_true",
        help="Interpret decoded bytes as text and print with encoding",
    )
    text_group.add_argument(
        "--encoding",
        default="utf-8",
        help="Text encoding for --text output (default: utf-8)",
    )

    parser.add_argument(
        "--strict",
        action="store_true",
        help="Validate Base64 alphabet (may reject inputs that would otherwise decode)",
    )

    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)

    data, source = read_input_bytes(args)
    if len(data) == 0:
        print("Error: no input provided (use --string, --input, or pipe data to stdin)", file=sys.stderr)
        return 2

    cleaned = clean_and_fix_padding(
        data=data,
        urlsafe=args.urlsafe,
        ignore_garbage=args.ignore_garbage,
        fix_padding=args.fix_padding,
    )

    try:
        decoded = decode_base64(cleaned, urlsafe=args.urlsafe, validate=args.strict and not args.urlsafe)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.output:
        try:
            with open(args.output, "wb") as f:
                f.write(decoded)
        except OSError as exc:
            print(f"Error: failed to write output file {args.output}: {exc}", file=sys.stderr)
            return 2
        return 0

    if args.text:
        try:
            text = decoded.decode(args.encoding, errors="replace")
        except LookupError:
            print(f"Error: unknown encoding: {args.encoding}", file=sys.stderr)
            return 2
        sys.stdout.write(text)
        return 0

    # Raw bytes to stdout
    try:
        sys.stdout.buffer.write(decoded)
    except Exception as exc:  # pragma: no cover
        print(f"Error: failed to write to stdout: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))