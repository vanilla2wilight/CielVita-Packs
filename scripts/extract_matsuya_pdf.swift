#!/usr/bin/env swift
// Extract all official menu nutrition rows from Matsuya Japan PDF (2026-12-15).

import Foundation
import PDFKit

struct RawMatsuyaRow: Codable {
    let page: Int
    let name: String
    let kcal: Double
    let proteinG: Double
    let fatG: Double
    let carbsG: Double
    let saltG: Double
}

guard CommandLine.arguments.count >= 3 else {
    fputs("Usage: extract_matsuya_pdf.swift <input.pdf> <output.json>\n", stderr)
    exit(2)
}

let doc = PDFDocument(url: URL(fileURLWithPath: CommandLine.arguments[1]))!
let outputPath = CommandLine.arguments[2]

struct LineBox {
    let x: Double
    let y: Double
    let text: String
}

func parseFirstFloats(_ text: String, count: Int) -> [Double]? {
    let parts = text.split(whereSeparator: { $0.isWhitespace }).map(String.init)
    guard parts.count >= count else { return nil }
    var vals: [Double] = []
    for i in 0..<count {
        let clean = parts[i].replacingOccurrences(of: ",", with: "")
        guard let v = Double(clean) else { return nil }
        vals.append(v)
    }
    return vals
}

var rows: [RawMatsuyaRow] = []

for pageIdx in 1..<doc.pageCount {
    guard let page = doc.page(at: pageIdx),
          let fullSel = page.selection(for: page.bounds(for: .mediaBox)) else { continue }
    let lines: [LineBox] = fullSel.selectionsByLine().compactMap { sel in
        let b = sel.bounds(for: page)
        let t = (sel.string ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        guard !t.isEmpty else { return nil }
        return LineBox(x: Double(b.origin.x), y: Double(b.origin.y), text: t)
    }

    let nameLines = lines.filter { $0.x >= 28 && $0.x <= 70 && $0.y < 495 && $0.y > 20 }.sorted { $0.y > $1.y }
    let leftNumLines = lines.filter { $0.x >= 165 && $0.x <= 210 && $0.y < 495 }
    let rightNumLines = lines.filter { $0.x >= 265 && $0.x <= 305 && $0.y < 495 }

    for nl in nameLines {
        if nl.text == "メニュー" || nl.text.hasPrefix("※") { continue }
        guard let lMatch = leftNumLines.min(by: { abs($0.y - nl.y) < abs($1.y - nl.y) }),
              abs(lMatch.y - nl.y) <= 3.5,
              let lVals = parseFirstFloats(lMatch.text, count: 3),
              let rMatch = rightNumLines.min(by: { abs($0.y - nl.y) < abs($1.y - nl.y) }),
              abs(rMatch.y - nl.y) <= 3.5,
              let rVals = parseFirstFloats(rMatch.text, count: 2) else {
            continue
        }
        rows.append(RawMatsuyaRow(
            page: pageIdx + 1,
            name: nl.text,
            kcal: lVals[0],
            proteinG: lVals[1],
            fatG: lVals[2],
            carbsG: rVals[0],
            saltG: rVals[1]
        ))
    }
}

let encoder = JSONEncoder()
encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
let data = try encoder.encode(rows)
try data.write(to: URL(fileURLWithPath: outputPath))
print("Extracted \(rows.count) Matsuya rows to \(outputPath)")
