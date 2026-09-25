import Foundation
import AppKit
import PDFKit
import Vision
import AVFoundation
import Speech
import UniformTypeIdentifiers

/// Categories of supported files for Markdown conversion.
enum FileCategory: String, CaseIterable, Identifiable {
    case document = "Document"
    case pdf = "PDF"
    case image = "Image"
    case video = "Video"
    case text = "Text"
    case unsupported = "Unsupported"

    var id: String { rawValue }

    var systemImage: String {
        switch self {
        case .document: return "doc.text.fill"
        case .pdf: return "doc.richtext.fill"
        case .image: return "photo.fill"
        case .video: return "film.fill"
        case .text: return "doc.plaintext.fill"
        case .unsupported: return "doc.questionmark"
        }
    }
}

enum ConversionError: LocalizedError {
    case unsupportedFormat(String)
    case cannotReadFile(String)
    case cannotOpenPDF
    case cannotLoadImage
    case ocrFailed(String)
    case videoProcessingFailed(String)
    case cancelled

    var errorDescription: String? {
        switch self {
        case .unsupportedFormat(let ext):
            return "Unsupported file extension: .\(ext)"
        case .cannotReadFile(let reason):
            return "Cannot read file: \(reason)"
        case .cannotOpenPDF:
            return "Unable to open PDF document."
        case .cannotLoadImage:
            return "Unable to load image for OCR."
        case .ocrFailed(let reason):
            return "OCR recognition failed: \(reason)"
        case .videoProcessingFailed(let reason):
            return "Video processing failed: \(reason)"
        case .cancelled:
            return "Conversion was cancelled."
        }
    }
}

/// Core conversion engine for extracting text and formatting into Markdown.
actor FileConverter {

    // MARK: - File Type Identification

    static func category(for url: URL) -> FileCategory {
        let ext = url.pathExtension.lowercased()

        // Ignore temporary or markdown files
        if ext == "md" || ext == "markdown" {
            return .unsupported
        }

        // PDF
        if ext == "pdf" {
            return .pdf
        }

        // Documents (Word, Rich Text, etc.)
        if ["docx", "doc", "rtf", "rtfd", "odt"].contains(ext) {
            return .document
        }

        // Images
        if ["png", "jpg", "jpeg", "tiff", "tif", "heic", "heif", "webp", "bmp", "gif"].contains(ext) {
            return .image
        }

        // Videos
        if ["mov", "mp4", "m4v", "avi", "mkv", "webm", "flv", "wmv"].contains(ext) {
            return .video
        }

        // Plain Text / Code / Markup
        if ["txt", "csv", "tsv", "json", "xml", "html", "htm", "swift", "py", "js", "ts",
            "c", "cpp", "h", "hpp", "java", "sh", "yaml", "yml", "log", "rst", "tex"].contains(ext) {
            return .text
        }

        return .unsupported
    }

    // MARK: - Main Conversion Dispatcher

    func convert(
        url: URL,
        onProgress: @escaping @Sendable (String) -> Void
    ) async throws -> String {
        let category = Self.category(for: url)
        let filename = url.lastPathComponent
        let formattedDate = ISO8601DateFormatter.string(from: Date(), timeZone: .current, formatOptions: [.withInternetDateTime])

        let bodyText: String
        switch category {
        case .document:
            onProgress("Extracting document text...")
            bodyText = try extractDocumentText(from: url)

        case .pdf:
            bodyText = try await extractPDFText(from: url, onProgress: onProgress)

        case .image:
            onProgress("Running OCR text recognition on image...")
            bodyText = try await extractImageOCR(from: url)

        case .video:
            bodyText = try await extractVideoContent(from: url, onProgress: onProgress)

        case .text:
            onProgress("Reading text file...")
            bodyText = try extractPlainText(from: url)

        case .unsupported:
            throw ConversionError.unsupportedFormat(url.pathExtension)
        }

        // Build Markdown header and structure
        let cleanText = bodyText.trimmingCharacters(in: .whitespacesAndNewlines)
        return """
        # \(filename)

        *Source: `\(url.path)`*
        *Converted to Markdown on: \(formattedDate)*
        *Type: \(category.rawValue)*

        ---

        \(cleanText.isEmpty ? "*[No extractable text found in file]*" : cleanText)
        """
    }

    // MARK: - Document Extraction (Word, RTF, RTFD)

    private func extractDocumentText(from url: URL) throws -> String {
        let ext = url.pathExtension.lowercased()

        // Explicit document types for Word & RTF
        if ext == "docx" {
            if let attrString = try? NSAttributedString(
                url: url,
                options: [.documentType: NSAttributedString.DocumentType.officeOpenXML],
                documentAttributes: nil
            ) {
                return attrString.string
            }
        } else if ext == "doc" {
            if let attrString = try? NSAttributedString(
                url: url,
                options: [.documentType: NSAttributedString.DocumentType.docFormat],
                documentAttributes: nil
            ) {
                return attrString.string
            }
        } else if ext == "rtf" {
            if let attrString = try? NSAttributedString(
                url: url,
                options: [.documentType: NSAttributedString.DocumentType.rtf],
                documentAttributes: nil
            ) {
                return attrString.string
            }
        } else if ext == "rtfd" {
            if let attrString = try? NSAttributedString(
                url: url,
                options: [.documentType: NSAttributedString.DocumentType.rtfd],
                documentAttributes: nil
            ) {
                return attrString.string
            }
        }

        // Generic NSAttributedString fallback
        if let attrString = try? NSAttributedString(url: url, options: [:], documentAttributes: nil) {
            return attrString.string
        }

        // Fallback to plain text
        return try extractPlainText(from: url)
    }

    // MARK: - Plain Text Extraction

    private func extractPlainText(from url: URL) throws -> String {
        let data = try Data(contentsOf: url)
        let encodings: [String.Encoding] = [.utf8, .isoLatin1, .macOSRoman, .windowsCP1252, .utf16]

        for encoding in encodings {
            if let string = String(data: data, encoding: encoding) {
                return string
            }
        }

        throw ConversionError.cannotReadFile("Unrecognized text encoding.")
    }

    // MARK: - PDF Extraction (with OCR fallback for scanned pages)

    private func extractPDFText(
        from url: URL,
        onProgress: @escaping @Sendable (String) -> Void
    ) async throws -> String {
        guard let document = PDFDocument(url: url) else {
            throw ConversionError.cannotOpenPDF
        }

        let totalPages = document.pageCount
        var pageSections: [String] = []

        for index in 0..<totalPages {
            if Task.isCancelled { throw ConversionError.cancelled }
            let pageNumber = index + 1
            onProgress("Processing PDF page \(pageNumber) of \(totalPages)...")

            guard let page = document.page(at: index) else { continue }

            var pageContent = page.string?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""

            // Scanned page without text layer: render and run OCR
            if pageContent.isEmpty {
                onProgress("Performing OCR on scanned PDF page \(pageNumber)...")
                let bounds = page.bounds(for: .mediaBox)
                let scale: CGFloat = 2.0
                let thumbnailSize = CGSize(width: max(bounds.width * scale, 800), height: max(bounds.height * scale, 800))
                let image = page.thumbnail(of: thumbnailSize, for: .mediaBox)

                if let cgImage = image.cgImage(forProposedRect: nil, context: nil, hints: nil) {
                    if let recognized = try? await performOCR(on: cgImage) {
                        pageContent = recognized.trimmingCharacters(in: .whitespacesAndNewlines)
                    }
                }
            }

            if !pageContent.isEmpty {
                pageSections.append("### Page \(pageNumber)\n\n\(pageContent)")
            }
        }

        return pageSections.joined(separator: "\n\n---\n\n")
    }

    // MARK: - Image OCR

    private func extractImageOCR(from url: URL) async throws -> String {
        guard let imageSource = CGImageSourceCreateWithURL(url as CFURL, nil),
              let cgImage = CGImageSourceCreateImageAtIndex(imageSource, 0, nil) else {
            throw ConversionError.cannotLoadImage
        }
        return try await performOCR(on: cgImage)
    }

    // MARK: - Vision OCR Helper

    private func performOCR(on cgImage: CGImage) async throws -> String {
        try await withCheckedThrowingContinuation { continuation in
            let request = VNRecognizeTextRequest { request, error in
                if let error = error {
                    continuation.resume(throwing: ConversionError.ocrFailed(error.localizedDescription))
                    return
                }

                guard let observations = request.results as? [VNRecognizedTextObservation] else {
                    continuation.resume(returning: "")
                    return
                }

                // Sort lines top-to-bottom
                let sortedObservations = observations.sorted { obs1, obs2 in
                    obs1.boundingBox.origin.y > obs2.boundingBox.origin.y
                }

                let lines = sortedObservations.compactMap { $0.topCandidates(1).first?.string }
                continuation.resume(returning: lines.joined(separator: "\n"))
            }

            request.recognitionLevel = .accurate
            request.usesLanguageCorrection = true
            request.automaticallyDetectsLanguage = true

            let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
            do {
                try handler.perform([request])
            } catch {
                continuation.resume(throwing: ConversionError.ocrFailed(error.localizedDescription))
            }
        }
    }

    // MARK: - Video Processing (Audio Transcription + Screen OCR)

    private func extractVideoContent(
        from url: URL,
        onProgress: @escaping @Sendable (String) -> Void
    ) async throws -> String {
        let asset = AVURLAsset(url: url)

        // 1. Audio Transcript
        onProgress("Transcribing audio from video...")
        let transcript = await transcribeAudio(from: asset, videoURL: url, onProgress: onProgress)

        if Task.isCancelled { throw ConversionError.cancelled }

        // 2. Video On-Screen OCR
        onProgress("Analyzing on-screen video frames for text...")
        let ocrSection = await extractVideoScreenOCR(from: asset, onProgress: onProgress)

        return """
        ## Audio Transcript

        \(transcript)

        ---

        ## On-Screen Text (OCR)

        \(ocrSection)
        """
    }

    // MARK: - Video Audio Transcription

    private func transcribeAudio(
        from asset: AVAsset,
        videoURL: URL,
        onProgress: @escaping @Sendable (String) -> Void
    ) async -> String {
        // Check for audio tracks
        guard let audioTracks = try? await asset.loadTracks(withMediaType: .audio), !audioTracks.isEmpty else {
            return "*No audio track detected in this video file.*"
        }

        // Check speech recognizer
        let locale = Locale.current
        guard let recognizer = SFSpeechRecognizer(locale: locale) ?? SFSpeechRecognizer(locale: Locale(identifier: "en-US")),
              recognizer.isAvailable else {
            return "*Speech recognizer is currently unavailable on this system.*"
        }

        // Export audio to temporary m4a file for SFSpeechURLRecognitionRequest
        let tempAudioURL = FileManager.default.temporaryDirectory
            .appendingPathComponent(UUID().uuidString)
            .appendingPathExtension("m4a")

        defer { try? FileManager.default.removeItem(at: tempAudioURL) }

        onProgress("Extracting audio track...")
        let exported = await exportAudio(from: asset, to: tempAudioURL)
        let recognitionURL = exported ? tempAudioURL : videoURL

        onProgress("Transcribing speech...")
        do {
            return try await withCheckedThrowingContinuation { continuation in
                let request = SFSpeechURLRecognitionRequest(url: recognitionURL)
                request.addsPunctuation = true
                request.shouldReportPartialResults = false

                recognizer.recognitionTask(with: request) { result, error in
                    if let error = error {
                        continuation.resume(throwing: error)
                    } else if let result = result, result.isFinal {
                        continuation.resume(returning: result.bestTranscription.formattedString)
                    }
                }
            }
        } catch {
            return "*Speech transcription note: \(error.localizedDescription)*"
        }
    }

    private func exportAudio(from asset: AVAsset, to destinationURL: URL) async -> Bool {
        guard let exportSession = AVAssetExportSession(asset: asset, presetName: AVAssetExportPresetAppleM4A) else {
            return false
        }

        do {
            try await exportSession.export(to: destinationURL, as: .m4a)
            return true
        } catch {
            return false
        }
    }

    // MARK: - Video Screen OCR

    private func extractVideoScreenOCR(
        from asset: AVAsset,
        onProgress: @escaping @Sendable (String) -> Void
    ) async -> String {
        guard let duration = try? await asset.load(.duration) else {
            return "*Unable to determine video duration.*"
        }

        let totalSeconds = CMTimeGetSeconds(duration)
        guard totalSeconds > 0 && !totalSeconds.isNaN else {
            return "*Video duration is zero.*"
        }

        let generator = AVAssetImageGenerator(asset: asset)
        generator.appliesPreferredTrackTransform = true
        generator.requestedTimeToleranceBefore = CMTime(seconds: 0.5, preferredTimescale: 600)
        generator.requestedTimeToleranceAfter = CMTime(seconds: 0.5, preferredTimescale: 600)

        // Sample frames every 2 seconds, capped at 60 samples maximum for performance
        let interval: Double = max(2.0, totalSeconds / 60.0)
        var sampleTimes: [CMTime] = []
        var t: Double = 0.0

        while t < totalSeconds {
            sampleTimes.append(CMTime(seconds: t, preferredTimescale: 600))
            t += interval
        }

        var results: [String] = []
        var previousRecognizedText = ""

        for (index, time) in sampleTimes.enumerated() {
            if Task.isCancelled { break }
            let currentSec = Int(CMTimeGetSeconds(time))
            let timestampString = String(format: "%02d:%02d", currentSec / 60, currentSec % 60)
            onProgress("Scanning video frame at \(timestampString) (\(index + 1)/\(sampleTimes.count))...")

            guard let (cgImage, _) = try? await generator.image(at: time) else {
                continue
            }

            if let recognized = try? await performOCR(on: cgImage) {
                let trimmed = recognized.trimmingCharacters(in: .whitespacesAndNewlines)
                // Deduplicate identical or empty screens
                if !trimmed.isEmpty && trimmed != previousRecognizedText {
                    results.append("### [\(timestampString)]\n\n\(trimmed)")
                    previousRecognizedText = trimmed
                }
            }
        }

        if results.isEmpty {
            return "*No on-screen text detected during video sampling.*"
        }

        return results.joined(separator: "\n\n")
    }
}
