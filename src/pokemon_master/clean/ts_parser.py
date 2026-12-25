"""Pure-Python parser for Pokémon Showdown TypeScript declarative data tables.

Parses `export const <Table>: <Type> = { ... };` files (`pokedex.ts`, `moves.ts`,
`items.ts`, `abilities.ts`, `learnsets.ts`, `formats-data.ts`, `typechart.ts`, `text/*.ts`),
preserving all declarative fields while safely skipping inline JS event handler methods.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class Token:
    kind: str  # "IDENT", "STR", "NUM", "PUNCT", "REGEX", "EOF"
    value: Any
    pos: int


_REGEX_PRECEDING_PUNCTS = {"(", "=", ":", ",", "!", "&", "|", "?", "{", "}", "[", ";", "~", "^"}
_REGEX_PRECEDING_IdENTS = {"return", "case", "throw", "typeof", "void", "delete", "in", "of"}


def tokenize_ts(src: str) -> list[Token]:
    """Tokenize a Showdown TypeScript data file, handling comments, strings, and regexes."""
    tokens: list[Token] = []
    n = len(src)
    i = 0

    while i < n:
        ch = src[i]

        # Whitespace
        if ch in " \t\r\n":
            i += 1
            continue

        # Comments or Regex or Division
        if ch == "/":
            if i + 1 < n and src[i + 1] == "/":
                nl = src.find("\n", i + 2)
                i = n if nl == -1 else nl + 1
                continue
            if i + 1 < n and src[i + 1] == "*":
                end = src.find("*/", i + 2)
                i = n if end == -1 else end + 2
                continue

            # Determine whether '/' starts a JS regex literal
            prev = tokens[-1] if tokens else None
            is_regex = (
                prev is None
                or (prev.kind == "PUNCT" and prev.value in _REGEX_PRECEDING_PUNCTS)
                or (prev.kind == "IDENT" and prev.value in _REGEX_PRECEDING_IdENTS)
            )
            if is_regex:
                start = i
                i += 1
                in_char_class = False
                while i < n:
                    rc = src[i]
                    if rc == "\\":
                        i += 2
                        continue
                    if rc == "[":
                        in_char_class = True
                    elif rc == "]":
                        in_char_class = False
                    elif rc == "/" and not in_char_class:
                        i += 1
                        while i < n and src[i].isalpha():
                            i += 1
                        break
                    i += 1
                tokens.append(Token("REGEX", src[start:i], start))
                continue

            tokens.append(Token("PUNCT", "/", i))
            i += 1
            continue

        # Strings: '...', "...", `...`
        if ch in ("'", '"', "`"):
            quote = ch
            start = i
            i += 1
            buf: list[str] = []
            while i < n:
                sc = src[i]
                if sc == "\\":
                    if i + 1 < n:
                        esc = src[i + 1]
                        if esc == "n":
                            buf.append("\n")
                            i += 2
                        elif esc == "t":
                            buf.append("\t")
                            i += 2
                        elif esc == "r":
                            buf.append("\r")
                            i += 2
                        elif esc == "u" and i + 6 <= n:
                            hex_part = src[i + 2 : i + 6]
                            try:
                                buf.append(chr(int(hex_part, 16)))
                                i += 6
                            except ValueError:
                                buf.append(esc)
                                i += 2
                        elif esc == "x" and i + 4 <= n:
                            hex_part = src[i + 2 : i + 4]
                            try:
                                buf.append(chr(int(hex_part, 16)))
                                i += 4
                            except ValueError:
                                buf.append(esc)
                                i += 2
                        else:
                            buf.append(esc)
                            i += 2
                    else:
                        i += 1
                    continue
                if sc == quote:
                    i += 1
                    break
                buf.append(sc)
                i += 1
            tokens.append(Token("STR", "".join(buf), start))
            continue

        # Numbers (including negative numbers when unary or standalone, and leading dot .5)
        if (
            ch.isdigit()
            or (ch == "." and i + 1 < n and src[i + 1].isdigit())
            or (
                ch == "-"
                and i + 1 < n
                and (src[i + 1].isdigit() or src[i + 1] == ".")
                and (
                    not tokens
                    or (
                        tokens[-1].kind == "PUNCT"
                        and tokens[-1].value in {":", ",", "[", "(", "=", "?"}
                    )
                )
            )
        ):
            start = i
            if src[i] == "-":
                i += 1
            has_dot = False
            while i < n and (src[i].isdigit() or (src[i] == "." and not has_dot)):
                if src[i] == ".":
                    has_dot = True
                i += 1
            raw_num = src[start:i]
            val: int | float = float(raw_num) if has_dot else int(raw_num)
            tokens.append(Token("NUM", val, start))
            continue

        # Identifiers / keywords
        if ch.isalpha() or ch in ("_", "$"):
            start = i
            i += 1
            while i < n and (src[i].isalnum() or src[i] in ("_", "$")):
                i += 1
            tokens.append(Token("IDENT", src[start:i], start))
            continue

        # Multi-char arrow '=>'
        if ch == "=" and i + 1 < n and src[i + 1] == ">":
            tokens.append(Token("PUNCT", "=>", i))
            i += 2
            continue

        # Spread '...'
        if ch == "." and i + 2 < n and src[i + 1 : i + 3] == "..":
            tokens.append(Token("PUNCT", "...", i))
            i += 3
            continue

        tokens.append(Token("PUNCT", ch, i))
        i += 1

    tokens.append(Token("EOF", None, n))
    return tokens


class _TSDataParser:
    def __init__(self, tokens: list[Token], src: str) -> None:
        self.tokens = tokens
        self.src = src
        self.idx = 0

    def peek(self, offset: int = 0) -> Token:
        pos = self.idx + offset
        if pos >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[pos]

    def next(self) -> Token:
        tok = self.peek()
        if tok.kind != "EOF":
            self.idx += 1
        return tok

    def skip_balanced(self, open_p: str, close_p: str) -> None:
        tok = self.next()
        if not (tok.kind == "PUNCT" and tok.value == open_p):
            raise ValueError(f"Expected '{open_p}' at pos {tok.pos}, got {tok}")
        depth = 1
        while depth > 0:
            t = self.next()
            if t.kind == "EOF":
                raise ValueError(f"Unclosed '{open_p}' starting near pos {tok.pos}")
            if t.kind == "PUNCT":
                if t.value == open_p:
                    depth += 1
                elif t.value == close_p:
                    depth -= 1

    def skip_until_property_end(self) -> None:
        """Skip a complex TS expression or arrow function until ',' or '}' at depth 0."""
        brace = 0
        paren = 0
        bracket = 0
        while True:
            t = self.peek()
            if t.kind == "EOF":
                return
            if t.kind == "PUNCT":
                if t.value == "{":
                    brace += 1
                elif t.value == "}":
                    if brace == 0 and paren == 0 and bracket == 0:
                        return
                    brace = max(0, brace - 1)
                elif t.value == "(":
                    paren += 1
                elif t.value == ")":
                    paren = max(0, paren - 1)
                elif t.value == "[":
                    bracket += 1
                elif t.value == "]":
                    bracket = max(0, bracket - 1)
                elif t.value == "," and brace == 0 and paren == 0 and bracket == 0:
                    return
            self.next()

    def skip_Trailing_type_assertion(self) -> None:
        """Skip trailing `as Foo` or `!` before `,` / `}` / `]`."""
        while True:
            t = self.peek()
            if t.kind == "PUNCT" and t.value == "!":
                self.next()
                continue
            if t.kind == "IDENT" and t.value in ("as", "satisfies"):
                self.skip_until_property_end()
                return
            break

    def parse_exported_object(self) -> dict[str, Any]:
        """Locate `export const <Name> ... = {` and parse the root object table."""
        while self.peek().kind != "EOF":
            t0 = self.peek(0)
            t1 = self.peek(1)
            if (
                t0.kind == "IDENT"
                and t0.value == "export"
                and t1.kind == "IDENT"
                and t1.value == "const"
            ):
                self.next()  # export
                self.next()  # const
                self.next()  # table identifier
                # Scan past optional `: TypeAnnotation` to top-level `=`
                angle = 0
                brace = 0
                paren = 0
                bracket = 0
                while self.peek().kind != "EOF":
                    tk = self.peek()
                    if tk.kind == "PUNCT":
                        if (
                            tk.value == "="
                            and angle == 0
                            and brace == 0
                            and paren == 0
                            and bracket == 0
                        ):
                            self.next()  # consume '='
                            return self.parse_object()
                        elif tk.value == "<":
                            angle += 1
                        elif tk.value == ">":
                            angle = max(0, angle - 1)
                        elif tk.value == "{":
                            brace += 1
                        elif tk.value == "}":
                            brace = max(0, brace - 1)
                        elif tk.value == "(":
                            paren += 1
                        elif tk.value == ")":
                            paren = max(0, paren - 1)
                        elif tk.value == "[":
                            bracket += 1
                        elif tk.value == "]":
                            bracket = max(0, bracket - 1)
                    self.next()
            self.next()
        raise ValueError("No `export const <Name> = { ... }` table found in TypeScript file.")

    def parse_object(self) -> dict[str, Any]:
        open_tok = self.next()
        if not (open_tok.kind == "PUNCT" and open_tok.value == "{"):
            raise ValueError(f"Expected '{{' at pos {open_tok.pos}, got {open_tok}")

        obj: dict[str, Any] = {}
        while True:
            t = self.peek()
            if t.kind == "EOF":
                break
            if t.kind == "PUNCT" and t.value == "}":
                self.next()
                break
            if t.kind == "PUNCT" and t.value == ",":
                self.next()
                continue

            # Spread `...otherObj` inside object
            if t.kind == "PUNCT" and t.value == "...":
                self.skip_until_property_end()
                continue

            # Optional modifiers like `readonly` or `async` or `*`
            if t.kind == "IDENT" and t.value in ("readonly", "async", "get", "set"):
                if self.peek(1).kind in ("IDENT", "STR", "NUM"):
                    self.next()
                    t = self.peek()

            # Property key
            if t.kind in ("IDENT", "STR", "NUM"):
                key = str(self.next().value)
            elif t.kind == "PUNCT" and t.value == "[":
                # Computed property `[foo]: bar` -> skip cleanly
                self.skip_balanced("[", "]")
                self.skip_until_property_end()
                continue
            else:
                self.skip_until_property_end()
                continue

            # Optional `?` on key
            if self.peek().kind == "PUNCT" and self.peek().value == "?":
                self.next()

            sep = self.peek()
            # Method shorthand: `onHit(target, source, move) [: ReturnType] { ... }`
            if sep.kind == "PUNCT" and (sep.value == "(" or sep.value == "<"):
                if sep.value == "<":
                    self.skip_balanced("<", ">")
                if self.peek().kind == "PUNCT" and self.peek().value == "(":
                    self.skip_balanced("(", ")")
                # Skip optional return type annotation until method body `{`
                while self.peek().kind != "EOF":
                    if self.peek().kind == "PUNCT" and self.peek().value == "{":
                        self.skip_balanced("{", "}")
                        break
                    self.next()
                if self.peek().kind == "PUNCT" and self.peek().value == ",":
                    self.next()
                continue

            if not (sep.kind == "PUNCT" and sep.value == ":"):
                self.skip_until_property_end()
                continue
            self.next()  # consume ':'

            val = self.parse_value()
            if val is not _SKIPPED_CALLABLE:
                obj[key] = val

            self.skip_Trailing_type_assertion()
            if self.peek().kind == "PUNCT" and self.peek().value == ",":
                self.next()

        return obj

    def parse_array(self) -> list[Any]:
        open_tok = self.next()
        if not (open_tok.kind == "PUNCT" and open_tok.value == "["):
            raise ValueError(f"Expected '[' at pos {open_tok.pos}, got {open_tok}")
        arr: list[Any] = []
        while True:
            t = self.peek()
            if t.kind == "EOF":
                break
            if t.kind == "PUNCT" and t.value == "]":
                self.next()
                break
            if t.kind == "PUNCT" and t.value == ",":
                self.next()
                continue
            val = self.parse_value()
            if val is not _SKIPPED_CALLABLE:
                arr.append(val)
            self.skip_Trailing_type_assertion()
            if self.peek().kind == "PUNCT" and self.peek().value == ",":
                self.next()
        return arr

    def parse_value(self) -> Any:
        t = self.peek()
        if t.kind == "STR":
            s = self.next().value
            # Handle rare string concatenation `"a" + "b"`
            while (
                self.peek().kind == "PUNCT"
                and self.peek().value == "+"
                and self.peek(1).kind == "STR"
            ):
                self.next()
                s += self.next().value
            return s
        if t.kind == "NUM":
            return self.next().value
        if t.kind == "PUNCT":
            if t.value == "{":
                return self.parse_object()
            if t.value == "[":
                return self.parse_array()
            if t.value == "(":
                # Arrow function `(a, b) => ...` or parenthesized value
                self.skip_until_property_end()
                return _SKIPPED_CALLABLE
        if t.kind == "IDENT":
            if t.value == "true":
                self.next()
                return True
            if t.value == "false":
                self.next()
                return False
            if t.value in ("null", "undefined"):
                self.next()
                return None
            if t.value == "function":
                self.skip_until_property_end()
                return _SKIPPED_CALLABLE
            # Arrow function `x => ...` or identifier reference
            if self.peek(1).kind == "PUNCT" and self.peek(1).value == "=>":
                self.skip_until_property_end()
                return _SKIPPED_CALLABLE
            ident_val = self.next().value
            # Handle member enum access like `Foo.Bar`
            while (
                self.peek().kind == "PUNCT"
                and self.peek().value == "."
                and self.peek(1).kind == "IDENT"
            ):
                self.next()
                ident_val = f"{ident_val}.{self.next().value}"
            return ident_val

        self.skip_until_property_end()
        return _SKIPPED_CALLABLE


_SKIPPED_CALLABLE = object()


def parse_showdown_ts_table(src: str) -> dict[str, Any]:
    """Parse a Showdown `.ts` data module into a plain Python dictionary."""
    tokens = tokenize_ts(src)
    parser = _TSDataParser(tokens, src)
    return parser.parse_exported_object()
