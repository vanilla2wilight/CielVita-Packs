#!/usr/bin/env swift
// Extract structured restaurant dish cards (Chapter 2, 175 cards) from
// Laoxiangji Traceability Report 2.0 PDF using PDFKit bounding-box geometry.

import Foundation
import PDFKit

struct RawLine {
    let x: Double
    let y: Double
    let width: Double
    let height: Double
    let text: String

    var centerX: Double { x + width / 2.0 }
    var centerY: Double { y + height / 2.0 }
    var maxX: Double { x + width }
}

struct ExtractedDish: Codable {
    let page: Int
    let section: String
    let title: String
    let flavor: String?
    let prepGrade: String?
    let ingredients: String?
    let caloriesPer100g: String?
    let proteinPer100g: String?
    let fatPer100g: String?
    let carbsPer100g: String?
    let sodiumPer100g: String?
    let rawNutritionTokens: [String]
}

guard CommandLine.arguments.count >= 3 else {
    fputs("Usage: extract_laoxiangji_pdf.swift <input.pdf> <output.json>\n", stderr)
    exit(2)
}

let inputPath = CommandLine.arguments[1]
let outputPath = CommandLine.arguments[2]

guard let doc = PDFDocument(url: URL(fileURLWithPath: inputPath)) else {
    fputs("Error: could not open PDF at \(inputPath)\n", stderr)
    exit(1)
}

// Section page ranges from Chapter 2 outline (1-indexed page numbers)
func sectionName(forPage page1: Int) -> String {
    switch page1 {
    case 36...157: return "正餐菜品"
    case 158...166: return "炸品"
    case 167...186: return "主食"
    case 187...214: return "早餐"
    case 215...217: return "饮品"
    default: return "其他"
    }
}

func cleanText(_ s: String) -> String {
    s.replacingOccurrences(of: "\u{00a0}", with: " ")
        .trimmingCharacters(in: .whitespacesAndNewlines)
}

func isNutritionToken(_ s: String) -> Bool {
    let trimmed = s.trimmingCharacters(in: .whitespacesAndNewlines)
    if trimmed == "/" || trimmed == "-" { return true }
    // Allow numbers like "139", "4.2", "0", "1,234", or multiple space-separated tokens like "/ / / / /"
    let parts = trimmed.split(whereSeparator: { $0.isWhitespace })
    guard !parts.isEmpty else { return false }
    for part in parts {
        let p = String(part)
        if p == "/" || p == "-" { continue }
        let normalized = p.replacingOccurrences(of: ",", with: "")
        if Double(normalized) == nil { return false }
    }
    return true
}

var results: [ExtractedDish] = []

for pageIdx in 35..<min(218, doc.pageCount) {
    let page1 = pageIdx + 1
    guard let page = doc.page(at: pageIdx) else { continue }
    let fullText = page.string ?? ""
    guard fullText.contains("热量") && (fullText.contains("营养成分") || fullText.contains("营养信息") || fullText.contains("营养成本")) else {
        continue
    }
    guard let fullSel = page.selection(for: page.bounds(for: .mediaBox)) else { continue }

    let rawLines: [RawLine] = fullSel.selectionsByLine().compactMap { sel in
        let b = sel.bounds(for: page)
        let t = cleanText(sel.string ?? "")
        guard !t.isEmpty else { return nil }
        // Ignore diagonal watermark and page footer number
        if t == "老乡鸡菜品溯源报告" || (b.origin.y < 60 && t.hasPrefix("-")) {
            return nil
        }
        return RawLine(
            x: Double(b.origin.x),
            y: Double(b.origin.y),
            width: Double(b.size.width),
            height: Double(b.size.height),
            text: t
        )
    }

    // Locate the nutrition header row via "热量" and "蛋白质" / "脂肪" / "碳水化合物" / "钠"
    guard let kcalHeader = rawLines.first(where: { $0.text.contains("热量") }) else { continue }
    let headerY = kcalHeader.y

    // Find column header centers near headerY (headers can wrap over ~25pt vertically)
    let headerCandidates = rawLines.filter { abs($0.y - headerY) <= 28 }
    let kcalColX = headerCandidates.first(where: { $0.text.contains("热量") })?.centerX ?? 185.0
    let proteinColX = headerCandidates.first(where: { $0.text.contains("蛋白质") })?.centerX ?? 262.0
    let fatColX = headerCandidates.first(where: { $0.text.contains("脂肪") })?.centerX ?? 335.0
    let carbsColX = headerCandidates.first(where: { $0.text.contains("碳水") })?.centerX ?? 408.0
    let sodiumColX = headerCandidates.first(where: { $0.text.contains("钠") })?.centerX ?? 482.0

    // Find the nutrition value row directly below the header (typically 12..42pt below kcalHeader.y)
    let valueCandidates = rawLines.filter { line in
        let dy = headerY - line.y
        return dy >= 8.0 && dy <= 52.0 && line.x >= 135.0 && isNutritionToken(line.text)
    }

    // Group value candidates by Y (within 6pt) and pick the cluster closest to the header
    var yClusters: [[RawLine]] = []
    for cand in valueCandidates.sorted(by: { $0.y > $1.y }) {
        if let idx = yClusters.firstIndex(where: { abs($0[0].y - cand.y) <= 6.0 }) {
            yClusters[idx].append(cand)
        } else {
            yClusters.append([cand])
        }
    }
    let bestRow = yClusters.first ?? []

    // Expand any multi-token line (e.g., "/ / / / /" or "87 4.3 9.2") into positioned tokens
    var positionedTokens: [(x: Double, text: String)] = []
    for line in bestRow.sorted(by: { $0.x < $1.x }) {
        let parts = line.text.split(whereSeparator: { $0.isWhitespace }).map(String.init)
        if parts.count == 1 {
            positionedTokens.append((line.centerX, parts[0]))
        } else {
            let step = line.width / Double(parts.count)
            for (i, part) in parts.enumerated() {
                positionedTokens.append((line.x + step * (Double(i) + 0.5), part))
            }
        }
    }

    let cols: [(name: String, cx: Double)] = [
        ("kcal", kcalColX),
        ("protein", proteinColX),
        ("fat", fatColX),
        ("carbs", carbsColX),
        ("sodium", sodiumColX),
    ]

    var colValues: [String: String] = [:]
    if positionedTokens.count == 5 {
        // Assign strictly left-to-right when all 5 tokens are present on the row
        let sortedTokens = positionedTokens.sorted(by: { $0.x < $1.x })
        for (idx, col) in cols.enumerated() {
            colValues[col.name] = sortedTokens[idx].text
        }
    } else {
        // Assign each token to its nearest column header by X center (tolerance 48pt)
        for tok in positionedTokens {
            if let nearest = cols.min(by: { abs($0.cx - tok.x) < abs($1.cx - tok.x) }),
               abs(nearest.cx - tok.x) <= 48.0,
               colValues[nearest.name] == nil {
                colValues[nearest.name] = tok.text
            }
        }
    }

    // Extract dish title: lines in the title box (left of "味型"/"最佳风味期", above "加工等级")
    let flavorLabelX = rawLines.first(where: { $0.text.hasPrefix("味型") })?.x ?? 255.0
    let prepLabelY = rawLines.first(where: { $0.text.hasPrefix("加工等级") })?.y ?? (headerY + 45.0)
    let basicInfoMaxX = rawLines.first(where: { $0.text == "基本信息" })?.maxX ?? 138.0

    let titleLines = rawLines.filter { line in
        line.x >= (basicInfoMaxX - 2.0)
            && line.centerX < (flavorLabelX - 4.0)
            && line.y > (prepLabelY + 12.0)
            && line.y < 775.0
            && line.text != "基本信息"
            && !line.text.hasPrefix("最佳风味期")
            && !line.text.hasPrefix("味型")
            && !line.text.hasPrefix("一、")
            && !line.text.hasPrefix("二、")
            && !line.text.hasPrefix("三、")
            && !line.text.hasPrefix("四、")
            && !line.text.hasPrefix("五、")
            && !line.text.hasPrefix("（一")
            && !line.text.hasPrefix("（二")
            && !line.text.hasPrefix("（三")
    }.sorted(by: { $0.y > $1.y })

    let title = titleLines.map(\.text).joined()
        .replacingOccurrences(of: " ", with: "")
        .trimmingCharacters(in: .whitespacesAndNewlines)

    // Extract flavor
    var flavor: String? = nil
    if let flLine = rawLines.first(where: { $0.text.hasPrefix("味型") }) {
        let remainder = flLine.text.replacingOccurrences(of: "味型", with: "").trimmingCharacters(in: .whitespacesAndNewlines)
        if !remainder.isEmpty {
            flavor = remainder
        } else if let rightLine = rawLines.first(where: { abs($0.y - flLine.y) <= 6.0 && $0.x > flLine.maxX + 5.0 }) {
            flavor = rightLine.text
        }
    }

    // Extract preparation grade ("加工等级")
    var prepGrade: String? = nil
    if let pgLine = rawLines.first(where: { $0.text.hasPrefix("加工等级") }) {
        let remainder = pgLine.text.replacingOccurrences(of: "加工等级", with: "").trimmingCharacters(in: .whitespacesAndNewlines)
        if !remainder.isEmpty {
            prepGrade = remainder
        } else if let rightLine = rawLines.first(where: { abs($0.y - pgLine.y) <= 6.0 && $0.x > pgLine.maxX + 5.0 }) {
            prepGrade = rightLine.text
        }
    }

    // Extract ingredients ("配料") between prepLabelY and headerY
    var ingredients: String? = nil
    if let ingLabel = rawLines.first(where: { $0.text == "配料" }) {
        let ingLines = rawLines.filter { line in
            line.x > ingLabel.maxX + 5.0
                && line.y <= (prepLabelY - 6.0)
                && line.y > (headerY + 6.0)
        }.sorted(by: { $0.y > $1.y })
        let joined = ingLines.map(\.text).joined()
            .replacingOccurrences(of: " ", with: "")
        if !joined.isEmpty {
            ingredients = joined
        }
    }

    results.append(ExtractedDish(
        page: page1,
        section: sectionName(forPage: page1),
        title: title,
        flavor: flavor == "/" ? nil : flavor,
        prepGrade: prepGrade == "/" ? nil : prepGrade,
        ingredients: ingredients,
        caloriesPer100g: colValues["kcal"],
        proteinPer100g: colValues["protein"],
        fatPer100g: colValues["fat"],
        carbsPer100g: colValues["carbs"],
        sodiumPer100g: colValues["sodium"],
        rawNutritionTokens: positionedTokens.sorted(by: { $0.x < $1.x }).map(\.text)
    ))
}

let encoder = JSONEncoder()
encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
let data = try encoder.encode(results)
try data.write(to: URL(fileURLWithPath: outputPath))
print("Extracted \(results.count) dish cards to \(outputPath)")
