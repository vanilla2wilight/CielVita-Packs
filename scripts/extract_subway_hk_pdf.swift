#!/usr/bin/env swift
// Extract AVG QTY Per Serve nutrition rows (Pages 1..3) from Subway HK/Macau official PDF.

import Foundation
import PDFKit

struct RawSubwayRow: Codable {
    let page: Int
    let section: String
    let name: String
    let servingG: Double
    let kcal: Double
    let proteinG: Double
    let fatG: Double
    let satFatG: Double
    let transFatG: Double
    let cholesterolMg: Double
    let carbsG: Double
    let fiberG: Double
    let sugarsG: Double
    let sodiumMg: Double
}

guard CommandLine.arguments.count >= 3 else {
    fputs("Usage: extract_subway_hk_pdf.swift <input.pdf> <output.json>\n", stderr)
    exit(2)
}

let inputPath = CommandLine.arguments[1]
let outputPath = CommandLine.arguments[2]

guard let doc = PDFDocument(url: URL(fileURLWithPath: inputPath)) else {
    fputs("Error: could not open PDF at \(inputPath)\n", stderr)
    exit(1)
}

let knownSections: [String] = [
    "Subway 6-Inch® Subs with 6 grams of fat or Less",
    "Subway 6-Inch® Subs",
    "Salads",
    "Breakfast",
    "Sides",
    "Cookies",
    "Breads",
    "Sauces",
    "Cheeses",
    "Vegetables",
    "Extras",
]

func parseNumbers(_ text: String) -> [Double]? {
    let parts = text.split(whereSeparator: { $0.isWhitespace }).map(String.init)
    guard parts.count == 11 else { return nil }
    var nums: [Double] = []
    for p in parts {
        let clean = p.replacingOccurrences(of: ",", with: "")
        guard let v = Double(clean) else { return nil }
        nums.append(v)
    }
    return nums
}

var rows: [RawSubwayRow] = []
var currentSection = "Subway 6-Inch® Subs"

// Pages 1..3 contain AVG QTY Per Serve (Pages 4..6 are PER 100g)
let maxPerServePage = min(3, doc.pageCount)
for pageIdx in 0..<maxPerServePage {
    guard let page = doc.page(at: pageIdx),
          let fullSel = page.selection(for: page.bounds(for: .mediaBox)) else { continue }
    let fullText = page.string ?? ""
    if fullText.contains("AVG QTY PER 100g") && !fullText.contains("AVG QTY Per Serve") {
        break
    }

    struct LineItem {
        let x: Double
        let y: Double
        let text: String
    }

    let items: [LineItem] = fullSel.selectionsByLine().compactMap { sel in
        let b = sel.bounds(for: page)
        let t = (sel.string ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        guard !t.isEmpty else { return nil }
        return LineItem(x: Double(b.origin.x), y: Double(b.origin.y), text: t)
    }

    // Separate left-column labels (x < 250) and numeric data rows (x >= 260)
    let leftItems = items.filter { $0.x < 250 }.sorted { $0.y > $1.y }
    let rightRows = items.filter { $0.x >= 260 && parseNumbers($0.text) != nil }

    for left in leftItems {
        if let matchedSec = knownSections.first(where: { left.text.lowercased().hasPrefix($0.lowercased()) }) {
            currentSection = matchedSec
            continue
        }
        // Skip header/disclaimer lines
        if left.text.hasPrefix("AVG QTY") || left.text.hasPrefix("Values include") || left.text.hasPrefix("Amount on") || left.text.hasPrefix("Nutrition information") || left.text.hasPrefix("HONG KONG") || left.text.hasPrefix("NUTRITION") || left.text.hasPrefix("August ") {
            continue
        }
        // Match numeric row at same Y (within 4pt)
        guard let right = rightRows.min(by: { abs($0.y - left.y) < abs($1.y - left.y) }),
              abs(right.y - left.y) <= 4.5,
              let nums = parseNumbers(right.text) else {
            continue
        }
        rows.append(RawSubwayRow(
            page: pageIdx + 1,
            section: currentSection,
            name: left.text,
            servingG: nums[0],
            kcal: nums[1],
            proteinG: nums[2],
            fatG: nums[3],
            satFatG: nums[4],
            transFatG: nums[5],
            cholesterolMg: nums[6],
            carbsG: nums[7],
            fiberG: nums[8],
            sugarsG: nums[9],
            sodiumMg: nums[10]
        ))
    }
}

let encoder = JSONEncoder()
encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
let data = try encoder.encode(rows)
try data.write(to: URL(fileURLWithPath: outputPath))
print("Extracted \(rows.count) Subway per-serving rows to \(outputPath)")
