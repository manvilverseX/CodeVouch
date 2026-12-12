"""Shared zero-dependency JDK 17 C2 case.json helper bundled into sandbox-java workdirs."""

from __future__ import annotations

import hashlib

CASE_JSON_HELPER_PATH = "src/com/codevouch/gen/CaseJson.java"

CASE_JSON_JAVA = """package com.codevouch.gen;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Pure zero-dependency JSON parser and typed field accessor for C2 case.json inputs.
 * Contains strictly generic JSON parsing only; preserves trailing spaces and numeric text verbatim.
 */
public final class CaseJson {
    private final String src;
    private int pos;

    private CaseJson(String src) {
        this.src = src == null ? "" : src;
        this.pos = 0;
    }

    public static Map<String, Object> parseFile(Path path) {
        try {
            return parseObject(Files.readString(path, StandardCharsets.UTF_8));
        } catch (IOException e) {
            throw new UncheckedIOException("Failed to read case.json at " + path, e);
        }
    }

    @SuppressWarnings("unchecked")
    public static Map<String, Object> parseObject(String json) {
        Object parsed = parse(json);
        if (parsed instanceof Map) {
            return (Map<String, Object>) parsed;
        }
        throw new IllegalArgumentException("Expected top-level JSON object");
    }

    public static Object parse(String json) {
        CaseJson parser = new CaseJson(json);
        parser.skipWhitespace();
        Object value = parser.parseValue();
        parser.skipWhitespace();
        if (parser.pos < parser.src.length()) {
            throw new IllegalArgumentException("Unexpected trailing JSON content at index " + parser.pos);
        }
        return value;
    }

    public static String asString(Object value, String defaultValue) {
        if (value == null) {
            return defaultValue;
        }
        return String.valueOf(value);
    }

    public static String getString(Map<String, Object> map, String key, String defaultValue) {
        if (map == null || key == null || !map.containsKey(key)) {
            return defaultValue;
        }
        return asString(map.get(key), defaultValue);
    }

    @SuppressWarnings("unchecked")
    public static Map<String, Object> getObject(Map<String, Object> map, String key) {
        if (map == null || key == null) {
            return new LinkedHashMap<>();
        }
        Object v = map.get(key);
        if (v instanceof Map) {
            return (Map<String, Object>) v;
        }
        return new LinkedHashMap<>();
    }

    @SuppressWarnings("unchecked")
    public static List<Object> getArray(Map<String, Object> map, String key) {
        if (map == null || key == null) {
            return new ArrayList<>();
        }
        Object v = map.get(key);
        if (v instanceof List) {
            return (List<Object>) v;
        }
        return new ArrayList<>();
    }

    private void skipWhitespace() {
        while (pos < src.length()) {
            char c = src.charAt(pos);
            if (c == ' ' || c == '\\t' || c == '\\r' || c == '\\n') {
                pos++;
            } else {
                break;
            }
        }
    }

    private Object parseValue() {
        skipWhitespace();
        if (pos >= src.length()) {
            throw new IllegalArgumentException("Unexpected end of JSON input");
        }
        char c = src.charAt(pos);
        if (c == '{') {
            return parseObjectInternal();
        }
        if (c == '[') {
            return parseArrayInternal();
        }
        if (c == '"') {
            return parseString();
        }
        if (c == 't' && src.startsWith("true", pos)) {
            pos += 4;
            return Boolean.TRUE;
        }
        if (c == 'f' && src.startsWith("false", pos)) {
            pos += 5;
            return Boolean.FALSE;
        }
        if (c == 'n' && src.startsWith("null", pos)) {
            pos += 4;
            return null;
        }
        return parseNumberAsString();
    }

    private Map<String, Object> parseObjectInternal() {
        expect('{');
        Map<String, Object> map = new LinkedHashMap<>();
        skipWhitespace();
        if (peek('}')) {
            pos++;
            return map;
        }
        while (true) {
            skipWhitespace();
            String key = parseString();
            skipWhitespace();
            expect(':');
            Object val = parseValue();
            map.put(key, val);
            skipWhitespace();
            if (peek(',')) {
                pos++;
                continue;
            }
            expect('}');
            break;
        }
        return map;
    }

    private List<Object> parseArrayInternal() {
        expect('[');
        List<Object> list = new ArrayList<>();
        skipWhitespace();
        if (peek(']')) {
            pos++;
            return list;
        }
        while (true) {
            list.add(parseValue());
            skipWhitespace();
            if (peek(',')) {
                pos++;
                continue;
            }
            expect(']');
            break;
        }
        return list;
    }

    private String parseString() {
        expect('"');
        StringBuilder sb = new StringBuilder();
        while (pos < src.length()) {
            char c = src.charAt(pos++);
            if (c == '"') {
                return sb.toString();
            }
            if (c == '\\\\') {
                if (pos >= src.length()) {
                    throw new IllegalArgumentException("Unterminated JSON escape at index " + pos);
                }
                char esc = src.charAt(pos++);
                switch (esc) {
                    case '"': sb.append('"'); break;
                    case '\\\\': sb.append('\\\\'); break;
                    case '/': sb.append('/'); break;
                    case 'b': sb.append('\\b'); break;
                    case 'f': sb.append('\\f'); break;
                    case 'n': sb.append('\\n'); break;
                    case 'r': sb.append('\\r'); break;
                    case 't': sb.append('\\t'); break;
                    case 'u':
                        if (pos + 4 > src.length()) {
                            throw new IllegalArgumentException("Incomplete unicode escape at index " + pos);
                        }
                        String hex = src.substring(pos, pos + 4);
                        pos += 4;
                        sb.append((char) Integer.parseInt(hex, 16));
                        break;
                    default:
                        throw new IllegalArgumentException("Invalid JSON escape \\\\" + esc + " at index " + pos);
                }
            } else {
                sb.append(c);
            }
        }
        throw new IllegalArgumentException("Unterminated JSON string");
    }

    private String parseNumberAsString() {
        int start = pos;
        if (pos < src.length() && src.charAt(pos) == '-') {
            pos++;
        }
        int digitsStart = pos;
        while (pos < src.length() && Character.isDigit(src.charAt(pos))) {
            pos++;
        }
        if (pos == digitsStart) {
            throw new IllegalArgumentException("Invalid JSON token at index " + pos);
        }
        if (pos < src.length() && src.charAt(pos) == '.') {
            pos++;
            while (pos < src.length() && Character.isDigit(src.charAt(pos))) {
                pos++;
            }
        }
        if (pos < src.length() && (src.charAt(pos) == 'e' || src.charAt(pos) == 'E')) {
            pos++;
            if (pos < src.length() && (src.charAt(pos) == '+' || src.charAt(pos) == '-')) {
                pos++;
            }
            while (pos < src.length() && Character.isDigit(src.charAt(pos))) {
                pos++;
            }
        }
        return src.substring(start, pos);
    }

    private boolean peek(char expected) {
        return pos < src.length() && src.charAt(pos) == expected;
    }

    private void expect(char expected) {
        if (pos >= src.length() || src.charAt(pos) != expected) {
            throw new IllegalArgumentException("Expected '" + expected + "' at index " + pos);
        }
        pos++;
    }
}
"""

CASE_JSON_HELPER_SHA256 = hashlib.sha256(CASE_JSON_JAVA.encode("utf-8")).hexdigest()
