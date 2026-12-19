#!/usr/bin/env swift
// Extract structured beverage & food nutrition rows from Starbucks UK official Core PDFs (2026-11).

import Foundation
import PDFKit

struct RawStarbucksBeverage: Codable {
    let page: Int
    let section: String
    let product: String
    let size: String
    let kj: Double
    let kcal: Double
    let fatG: Double
    let satFatG: Double
    let carbsG: Double
    let sugarsG: Double
    let fibreG: Double
    let proteinG: Double
    let saltG: Double
    let caffeineMg: Double
}

struct RawStarbucksFood: Codable {
    let page: Int
    let section: String
    let product: String
    let kj: Double
    let kcal: Double
    let fatG: Double
    let satFatG: Double
    let carbsG: Double
    let sugarsG: Double
    let fibreG: Double
    let proteinG: Double
    let saltG: Double
}

struct RawStarbucksBundle: Codable {
    let beverages: [RawStarbucksBeverage]
    let foods: [RawStarbucksFood]
}

guard CommandLine.arguments.count >= 4 else {
    fputs("Usage: extract_starbucks_pdf.swift <bev.pdf> <food.pdf> <output.json>\n", stderr)
    exit(2)
}

let bevDoc = PDFDocument(url: URL(fileURLWithPath: CommandLine.arguments[1]))!
let foodDoc = PDFDocument(url: URL(fileURLWithPath: CommandLine.arguments[2]))!
let outputPath = CommandLine.arguments[3]

struct LineBox {
    let x: Double
    let y: Double
    let text: String
}

let validSizes: Set<String> = ["Short", "Tall", "Grande", "Venti", "Solo", "Doppio", "Single", "Double"]

func parseBevRow(_ text: String) -> (size: String, nums: [Double])? {
    let parts = text.split(whereSeparator: { $0.isWhitespace }).map(String.init)
    guard parts.count == 11, validSizes.contains(parts[0]) else { return nil }
    var nums: [Double] = []
    for p in parts.dropFirst() {
        let clean = p.replacingOccurrences(of: ",", with: "").replacingOccurrences(of: "<", with: "")
        if clean == "-" || clean == "tr" {
            nums.append(0)
        } else if let v = Double(clean) {
            nums.append(v)
        } else {
            return nil
        }
    }
    return (parts[0], nums)
}

func parseFoodRow(_ text: String) -> [Double]? {
    let parts = text.split(whereSeparator: { $0.isWhitespace }).map(String.init)
    guard parts.count == 9 else { return nil }
    var nums: [Double] = []
    for p in parts {
        let clean = p.replacingOccurrences(of: ",", with: "").replacingOccurrences(of: "<", with: "")
        if clean == "-" || clean == "tr" {
            nums.append(0)
        } else if let v = Double(clean) {
            nums.append(v)
        } else {
            return nil
        }
    }
    return nums
}

// 1. Extract Beverages
var beverages: [RawStarbucksBeverage] = []
for pageIdx in 0..<bevDoc.pageCount {
    guard let page = bevDoc.page(at: pageIdx),
          let fullSel = page.selection(for: page.bounds(for: .mediaBox)) else { continue }
    let lines: [LineBox] = fullSel.selectionsByLine().compactMap { sel in
        let b = sel.bounds(for: page)
        let t = (sel.string ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        guard !t.isEmpty else { return nil }
        return LineBox(x: Double(b.origin.x), y: Double(b.origin.y), text: t)
    }

    // Header line tells section, e.g. "| Nutrition & Allergen Guide | Beverages | Espresso"
    guard let headerLine = lines.first(where: { $0.text.contains("Nutrition & Allergen Guide") }) else { continue }
    let headerParts = headerLine.text.split(separator: "|").map { $0.trimmingCharacters(in: .whitespaces) }
    let section = headerParts.last ?? "Beverages"
    // Skip Syrups/Drizzles/Reserve add-ons to keep pack focused on finished drinks
    if section.contains("Syrup") || section.contains("Reserve") {
        continue
    }

    // Product column: x in [18, 40], y < 490
    let productLines = lines
        .filter { $0.x >= 18 && $0.x <= 40 && $0.y < 488 && $0.y > 20 && $0.text != "Product" }
        .sorted { $0.y > $1.y }

    // Group contiguous wrapped product name lines (vertical gap <= 12pt)
    var productBlocks: [(topY: Double, bottomY: Double, midY: Double, name: String)] = []
    var currentLines: [LineBox] = []
    for pl in productLines {
        if let prev = currentLines.last, (prev.y - pl.y) > 13.0 {
            let top = currentLines.first!.y
            let bot = currentLines.last!.y
            let joined = currentLines.map(\.text).joined(separator: " ")
                .replacingOccurrences(of: "  ", with: " ")
            productBlocks.append((top, bot, (top + bot) / 2.0, joined))
            currentLines = [pl]
        } else {
            currentLines.append(pl)
        }
    }
    if !currentLines.isEmpty {
        let top = currentLines.first!.y
        let bot = currentLines.last!.y
        let joined = currentLines.map(\.text).joined(separator: " ")
            .replacingOccurrences(of: "  ", with: " ")
        productBlocks.append((top, bot, (top + bot) / 2.0, joined))
    }

    guard !productBlocks.isEmpty else { continue }

    // Size/nutrition rows: x in [505, 535]
    let sizeLines = lines.filter { $0.x >= 505 && $0.x <= 535 && $0.y < 490 }
    for sl in sizeLines {
        guard let (size, nums) = parseBevRow(sl.text) else { continue }
        // Assign to nearest product block by Y midpoint (tolerance 32pt)
        guard let block = productBlocks.min(by: { abs($0.midY - sl.y) < abs($1.midY - sl.y) }),
              abs(block.midY - sl.y) <= 32.0 else {
            continue
        }
        beverages.append(RawStarbucksBeverage(
            page: pageIdx + 1,
            section: section,
            product: block.name,
            size: size,
            kj: nums[0],
            kcal: nums[1],
            fatG: nums[2],
            satFatG: nums[3],
            carbsG: nums[4],
            sugarsG: nums[5],
            fibreG: nums[6],
            proteinG: nums[7],
            saltG: nums[8],
            caffeineMg: nums[9]
        ))
    }
}

// 2. Extract Food
var foods: [RawStarbucksFood] = []
for pageIdx in 0..<foodDoc.pageCount {
    guard let page = foodDoc.page(at: pageIdx),
          let fullSel = page.selection(for: page.bounds(for: .mediaBox)) else { continue }
    let lines: [LineBox] = fullSel.selectionsByLine().compactMap { sel in
        let b = sel.bounds(for: page)
        let t = (sel.string ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        guard !t.isEmpty else { return nil }
        return LineBox(x: Double(b.origin.x), y: Double(b.origin.y), text: t)
    }

    guard let headerLine = lines.first(where: { $0.text.contains("Nutrition & Allergen Guide") }) else { continue }
    let headerParts = headerLine.text.split(separator: "|").map { $0.trimmingCharacters(in: .whitespaces) }
    let section = headerParts.last ?? "Food"

    let nutLines = lines.filter { $0.x >= 570 && $0.x <= 600 && $0.y < 488 && parseFoodRow($0.text) != nil }
    let prodLines = lines
        .filter { $0.x >= 18 && $0.x <= 40 && $0.y < 488 && $0.y > 20 && $0.text != "Product" }
        .sorted { $0.y > $1.y }

    // Exclude bold sub-category headers that have no numeric row near them
    var productBlocks: [(midY: Double, name: String)] = []
    var current: [LineBox] = []
    for pl in prodLines {
        if let prev = current.last, (prev.y - pl.y) > 11.5 {
            let mid = (current.first!.y + current.last!.y) / 2.0
            productBlocks.append((mid, current.map(\.text).joined(separator: " ")))
            current = [pl]
        } else {
            current.append(pl)
        }
    }
    if !current.isEmpty {
        let mid = (current.first!.y + current.last!.y) / 2.0
        productBlocks.append((mid, current.map(\.text).joined(separator: " ")))
    }

    for nl in nutLines {
        guard let nums = parseFoodRow(nl.text) else { continue }
        guard let block = productBlocks.min(by: { abs($0.midY - nl.y) < abs($1.midY - nl.y) }),
              abs(block.midY - nl.y) <= 22.0 else {
            continue
        }
        foods.append(RawStarbucksFood(
            page: pageIdx + 1,
            section: section,
            product: block.name,
            kj: nums[0],
            kcal: nums[1],
            fatG: nums[2],
            satFatG: nums[3],
            carbsG: nums[4],
            sugarsG: nums[5],
            fibreG: nums[6],
            proteinG: nums[7],
            saltG: nums[8]
        ))
    }
}

let bundle = RawStarbucksBundle(beverages: beverages, foods: foods)
let encoder = JSONEncoder()
encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
let data = try encoder.encode(bundle)
try data.write(to: URL(fileURLWithPath: outputPath))
print("Extracted \(beverages.count) Starbucks beverage rows + \(foods.count) food rows to \(outputPath)")
