import Foundation
import Vision
import PDFKit
import AppKit

// Script de OCR nativo para macOS usando Apple Vision Framework (Neural Engine)
// Uso: swift ocr_pdf.swift <archivo.pdf> [max_paginas]

guard CommandLine.arguments.count > 1 else {
    fputs("Uso: swift ocr_pdf.swift <archivo.pdf> [max_paginas]\n", stderr)
    exit(1)
}

let pdfPath = CommandLine.arguments[1]
let maxPages = CommandLine.arguments.count > 2 ? Int(CommandLine.arguments[2]) ?? 3 : 3

let fileURL = URL(fileURLWithPath: pdfPath)
guard let doc = PDFDocument(url: fileURL) else {
    fputs("Error: no se pudo abrir el PDF en \(pdfPath)\n", stderr)
    exit(1)
}

let pageCount = doc.pageCount
let pagesToProcess = min(pageCount, maxPages)

for i in 0..<pagesToProcess {
    guard let page = doc.page(at: i) else { continue }
    let pageRect = page.bounds(for: .mediaBox)
    
    // Renderizado a imagen 2x para máxima nitidez OCR
    let img = page.thumbnail(of: CGSize(width: pageRect.width * 2, height: pageRect.height * 2), for: .mediaBox)
    guard let cgImage = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
        continue
    }
    
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = true
    
    let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
    try? handler.perform([request])
    
    guard let observations = request.results else { continue }
    let pageText = observations.compactMap { $0.topCandidates(1).first?.string }.joined(separator: "\n")
    
    print("--- PÁGINA \(i + 1) ---")
    print(pageText)
}
