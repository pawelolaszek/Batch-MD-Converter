import Foundation
import SwiftUI
import AppKit
import Observation

/// Represents an individual file in the conversion queue.
struct ConversionItem: Identifiable, Equatable {
    let id = UUID()
    let sourceURL: URL
    var targetMDURL: URL
    let category: FileCategory
    var isExistingMD: Bool = false
    var status: ItemStatus = .pending
    var detailedProgress: String = "Pending"
    var errorMessage: String? = nil
    var characterCount: Int = 0
    var duration: TimeInterval = 0

    enum ItemStatus: Equatable {
        case pending
        case processing
        case completed
        case skipped(String)
        case failed(String)

        var title: String {
            switch self {
            case .pending: return "Waiting"
            case .processing: return "Processing"
            case .completed: return "Done"
            case .skipped(let reason): return "Skipped: \(reason)"
            case .failed(let error): return "Failed: \(error)"
            }
        }

        var systemIcon: String {
            switch self {
            case .pending: return "clock"
            case .processing: return "gearshape.arrow.triangle.2.circlepath"
            case .completed: return "checkmark.circle.fill"
            case .skipped: return "slash.circle.fill"
            case .failed: return "exclamationmark.triangle.fill"
            }
        }

        var iconColor: Color {
            switch self {
            case .pending: return .secondary
            case .processing: return .blue
            case .completed: return .green
            case .skipped: return .orange
            case .failed: return .red
            }
        }
    }
}

/// Central state manager for folder scanning, batch conversion, and progress tracking.
@Observable
@MainActor
final class ConversionManager {

    // MARK: - Selected Folder & Configuration

    var selectedFolderURL: URL?
    var exportToDuplicateFolder: Bool = false
    var addCustomSuffix: Bool = false {
        didSet {
            refreshTargetURLs()
        }
    }
    var customSuffix: String = "_converted" {
        didSet {
            refreshTargetURLs()
        }
    }
    var includeSubfolders: Bool = true
    var overwriteExisting: Bool = false
    var processDocuments: Bool = true
    var processPDFs: Bool = true
    var processImages: Bool = true
    var processVideos: Bool = true

    // MARK: - Computed Destination Folder

    var extractFolderURL: URL? {
        guard let folderURL = selectedFolderURL else { return nil }
        return folderURL.deletingLastPathComponent()
            .appendingPathComponent("\(folderURL.lastPathComponent) MD extract")
    }

    // MARK: - State & Queue

    var isScanning: Bool = false
    var isConverting: Bool = false
    var items: [ConversionItem] = []

    // MARK: - Progress Information

    var currentFileName: String = ""
    var currentStepDescription: String = ""
    var progress: Double = 0.0
    var processedCount: Int = 0
    var successCount: Int = 0
    var failedCount: Int = 0
    var skippedCount: Int = 0

    // MARK: - Private

    private var conversionTask: Task<Void, Never>?
    private let converter = FileConverter()

    // MARK: - Folder Selection

    func selectFolder() {
        let panel = NSOpenPanel()
        panel.canChooseFiles = false
        panel.canChooseDirectories = true
        panel.allowsMultipleSelection = false
        panel.canCreateDirectories = false
        panel.prompt = "Select Folder"
        panel.message = "Choose a folder to scan and batch convert to Markdown"

        if panel.runModal() == .OK, let url = panel.url {
            self.selectedFolderURL = url
            scanFolder()
        }
    }

    // MARK: - Path Helpers

    func relativePath(of url: URL, relativeTo baseURL: URL) -> String {
        let basePath = baseURL.standardizedFileURL.path
        let filePath = url.standardizedFileURL.path
        if filePath.hasPrefix(basePath) {
            var rel = String(filePath.dropFirst(basePath.count))
            if rel.hasPrefix("/") {
                rel = String(rel.dropFirst())
            }
            return rel
        }
        return url.lastPathComponent
    }

    func destinationMDURL(for fileURL: URL, isExistingMD: Bool) -> URL {
        let suffix = (addCustomSuffix && !customSuffix.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
            ? customSuffix.trimmingCharacters(in: .whitespacesAndNewlines)
            : ""

        if exportToDuplicateFolder, let extractFolder = extractFolderURL, let folderURL = selectedFolderURL {
            let rel = relativePath(of: fileURL, relativeTo: folderURL)
            let target = extractFolder.appendingPathComponent(rel)
            if isExistingMD {
                return target
            } else {
                let baseName = (target.lastPathComponent as NSString).deletingPathExtension
                let newFileName = "\(baseName)\(suffix).md"
                return target.deletingLastPathComponent().appendingPathComponent(newFileName)
            }
        } else {
            if isExistingMD {
                return fileURL
            } else {
                let baseName = fileURL.pathExtension.isEmpty
                    ? fileURL.lastPathComponent
                    : fileURL.deletingPathExtension().lastPathComponent
                let newFileName = "\(baseName)\(suffix).md"
                return fileURL.deletingLastPathComponent().appendingPathComponent(newFileName)
            }
        }
    }

    func refreshTargetURLs() {
        guard !isConverting else { return }
        for index in items.indices {
            items[index].targetMDURL = destinationMDURL(
                for: items[index].sourceURL,
                isExistingMD: items[index].isExistingMD
            )
        }
    }

    // MARK: - Folder Scanning

    func scanFolder() {
        guard let folderURL = selectedFolderURL else { return }

        let isSecurityScoped = folderURL.startAccessingSecurityScopedResource()
        defer {
            if isSecurityScoped {
                folderURL.stopAccessingSecurityScopedResource()
            }
        }

        isScanning = true
        resetProgress()

        let fm = FileManager.default
        let keys: [URLResourceKey] = [.isRegularFileKey, .isDirectoryKey, .isPackageKey]
        let options: FileManager.DirectoryEnumerationOptions = includeSubfolders
            ? [.skipsHiddenFiles, .skipsPackageDescendants]
            : [.skipsHiddenFiles, .skipsSubdirectoryDescendants, .skipsPackageDescendants]

        guard let enumerator = fm.enumerator(
            at: folderURL,
            includingPropertiesForKeys: keys,
            options: options
        ) else {
            isScanning = false
            return
        }

        var discovered: [ConversionItem] = []

        for case let fileURL as URL in enumerator {
            // Check if regular file
            guard let resourceValues = try? fileURL.resourceValues(forKeys: Set(keys)),
                  resourceValues.isRegularFile == true,
                  resourceValues.isPackage != true else {
                continue
            }

            let ext = fileURL.pathExtension.lowercased()
            let isMD = (ext == "md" || ext == "markdown")

            // If it's already a markdown file
            if isMD {
                if exportToDuplicateFolder {
                    let targetMDURL = destinationMDURL(for: fileURL, isExistingMD: true)
                    let item = ConversionItem(
                        sourceURL: fileURL,
                        targetMDURL: targetMDURL,
                        category: .text,
                        isExistingMD: true
                    )
                    discovered.append(item)
                }
                continue
            }

            let category = FileConverter.category(for: fileURL)

            // Filter according to user preferences
            switch category {
            case .document:
                guard processDocuments else { continue }
            case .pdf:
                guard processPDFs else { continue }
            case .image:
                guard processImages else { continue }
            case .video:
                guard processVideos else { continue }
            case .text:
                guard processDocuments else { continue }
            case .unsupported:
                continue
            }

            let targetMDURL = destinationMDURL(for: fileURL, isExistingMD: false)

            let item = ConversionItem(
                sourceURL: fileURL,
                targetMDURL: targetMDURL,
                category: category,
                isExistingMD: false
            )
            discovered.append(item)
        }

        self.items = discovered
        self.isScanning = false
    }

    // MARK: - Batch Conversion

    func startConversion() {
        guard !items.isEmpty, !isConverting, let folderURL = selectedFolderURL else { return }

        isConverting = true
        processedCount = 0
        successCount = 0
        failedCount = 0
        skippedCount = 0
        progress = 0.0

        let isSecurityScoped = folderURL.startAccessingSecurityScopedResource()

        conversionTask = Task { [weak self] in
            defer {
                if isSecurityScoped {
                    Task { @MainActor in
                        folderURL.stopAccessingSecurityScopedResource()
                    }
                }
            }

            guard let self = self else { return }

            for index in self.items.indices {
                if Task.isCancelled { break }

                let item = self.items[index]
                self.currentFileName = item.sourceURL.lastPathComponent
                self.items[index].status = .processing
                let startTime = Date()

                // Check if target file already exists and overwrite is disabled
                if FileManager.default.fileExists(atPath: item.targetMDURL.path) && !self.overwriteExisting {
                    self.items[index].status = .skipped("Target .md already exists")
                    self.items[index].detailedProgress = "Skipped (already exists)"
                    self.skippedCount += 1
                    self.processedCount += 1
                    self.progress = Double(self.processedCount) / Double(self.items.count)
                    continue
                }

                // Ensure destination directory structure exists
                let destDir = item.targetMDURL.deletingLastPathComponent()
                if !FileManager.default.fileExists(atPath: destDir.path) {
                    do {
                        try FileManager.default.createDirectory(at: destDir, withIntermediateDirectories: true, attributes: nil)
                    } catch {
                        self.items[index].status = .failed("Cannot create folder: \(error.localizedDescription)")
                        self.items[index].errorMessage = error.localizedDescription
                        self.failedCount += 1
                        self.processedCount += 1
                        self.progress = Double(self.processedCount) / Double(self.items.count)
                        continue
                    }
                }

                // Case A: Existing Markdown file in duplicate folder mode
                if item.isExistingMD {
                    self.currentStepDescription = "Copying existing Markdown file..."
                    self.items[index].detailedProgress = "Copying to extract folder..."

                    do {
                        if FileManager.default.fileExists(atPath: item.targetMDURL.path) {
                            try FileManager.default.removeItem(at: item.targetMDURL)
                        }
                        try FileManager.default.copyItem(at: item.sourceURL, to: item.targetMDURL)

                        let duration = Date().timeIntervalSince(startTime)
                        let charCount = (try? String(contentsOf: item.targetMDURL, encoding: .utf8))?.count ?? 0
                        self.items[index].status = .completed
                        self.items[index].characterCount = charCount
                        self.items[index].duration = duration
                        self.items[index].detailedProgress = "Copied to extract folder (\(charCount) chars)"
                        self.successCount += 1
                    } catch {
                        self.items[index].status = .failed(error.localizedDescription)
                        self.items[index].errorMessage = error.localizedDescription
                        self.items[index].detailedProgress = "Error: \(error.localizedDescription)"
                        self.failedCount += 1
                    }

                    self.processedCount += 1
                    self.progress = Double(self.processedCount) / Double(self.items.count)
                    continue
                }

                // Case B: Convert document, PDF, image, or video
                self.currentStepDescription = "Starting analysis..."
                self.items[index].detailedProgress = "Analyzing file..."

                do {
                    let converterRef = self.converter
                    let mdContent = try await converterRef.convert(url: item.sourceURL) { [weak self] step in
                        Task { @MainActor [weak self] in
                            self?.updateStepProgress(index: index, step: step)
                        }
                    }

                    if Task.isCancelled { break }

                    // Write markdown file
                    try mdContent.write(to: item.targetMDURL, atomically: true, encoding: .utf8)

                    let duration = Date().timeIntervalSince(startTime)
                    self.items[index].status = .completed
                    self.items[index].characterCount = mdContent.count
                    self.items[index].duration = duration
                    let destinationName = self.exportToDuplicateFolder ? "\(item.targetMDURL.lastPathComponent) (extract)" : item.targetMDURL.lastPathComponent
                    self.items[index].detailedProgress = "Saved \(destinationName) (\(mdContent.count) chars, \(String(format: "%.1fs", duration)))"
                    self.successCount += 1
                } catch {
                    self.items[index].status = .failed(error.localizedDescription)
                    self.items[index].errorMessage = error.localizedDescription
                    self.items[index].detailedProgress = "Error: \(error.localizedDescription)"
                    self.failedCount += 1
                }

                self.processedCount += 1
                self.progress = Double(self.processedCount) / Double(self.items.count)
            }

            self.isConverting = false
            self.currentFileName = ""
            self.currentStepDescription = "All tasks completed."
        }
    }

    private func updateStepProgress(index: Int, step: String) {
        self.currentStepDescription = step
        if self.items.indices.contains(index) {
            self.items[index].detailedProgress = step
        }
    }

    // MARK: - Cancellation

    func cancelConversion() {
        conversionTask?.cancel()
        conversionTask = nil
        isConverting = false
        currentStepDescription = "Conversion cancelled by user."
    }

    // MARK: - Reset

    func resetProgress() {
        processedCount = 0
        successCount = 0
        failedCount = 0
        skippedCount = 0
        progress = 0.0
        currentFileName = ""
        currentStepDescription = ""
    }
}
