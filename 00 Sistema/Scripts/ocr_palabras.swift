import Foundation
import Vision
import PDFKit
import AppKit

// OCR nativo (Apple Vision) que devuelve CADA PALABRA con su posición, en JSON, para que
// `ocr_buscable.py` construya una capa de texto invisible y los scripts de citas puedan leer el PDF.
// Uso: swift ocr_palabras.swift <archivo.pdf> [idiomas, p. ej. en-US,es-ES]
// Salida (stdout): [{"p":1,"w":595.0,"h":842.0,"palabras":[["texto",x0,y0,x1,y1],...]}, ...]
// Coordenadas en puntos PDF con origen arriba a la izquierda (como PyMuPDF).

guard CommandLine.arguments.count > 1 else {
    fputs("Uso: swift ocr_palabras.swift <archivo.pdf> [idiomas]\n", stderr)
    exit(1)
}
let langs = CommandLine.arguments.count > 2 ? CommandLine.arguments[2].split(separator: ",").map(String.init) : ["en-US", "es-ES"]
guard let doc = PDFDocument(url: URL(fileURLWithPath: CommandLine.arguments[1])) else {
    fputs("Error: no se pudo abrir el PDF\n", stderr)
    exit(1)
}

var salida: [[String: Any]] = []
for i in 0..<doc.pageCount {
    guard let page = doc.page(at: i) else { continue }
    let box = page.bounds(for: .cropBox)
    let escala: CGFloat = 3
    let img = page.thumbnail(of: CGSize(width: box.width * escala, height: box.height * escala), for: .cropBox)
    guard let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = false  // no «corregir» cifras ni siglas
    req.recognitionLanguages = langs
    try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
    var palabras: [[Any]] = []
    for obs in req.results ?? [] {
        guard let cand = obs.topCandidates(1).first else { continue }
        let s = cand.string
        var inicio: String.Index? = nil
        var idx = s.startIndex
        func cerrar(_ fin: String.Index) {
            guard let ini = inicio else { return }
            let r = ini..<fin
            if let bb = try? cand.boundingBox(for: r) {
                let b = bb.boundingBox
                palabras.append([String(s[r]), Double(b.minX * box.width), Double((1 - b.maxY) * box.height),
                                 Double(b.maxX * box.width), Double((1 - b.minY) * box.height)])
            }
            inicio = nil
        }
        while idx < s.endIndex {
            if s[idx] == " " { cerrar(idx) } else if inicio == nil { inicio = idx }
            idx = s.index(after: idx)
        }
        cerrar(s.endIndex)
    }
    salida.append(["p": i + 1, "w": Double(box.width), "h": Double(box.height), "palabras": palabras])
}
let datos = try JSONSerialization.data(withJSONObject: salida)
FileHandle.standardOutput.write(datos)
