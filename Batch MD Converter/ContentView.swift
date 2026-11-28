import SwiftUI
import AppKit

struct ContentView: View {
    @State private var manager = ConversionManager()
    @State private var searchText = ""
    @State private var selectedCategoryFilter: FileCategory? = nil
    @State private var previewItem: ConversionItem? = nil

    var filteredItems: [ConversionItem] {
        manager.items.filter { item in
            let matchesSearch = searchText.isEmpty ||
                item.sourceURL.lastPathComponent.localizedCaseInsensitiveContains(searchText) ||
                item.sourceURL.path.localizedCaseInsensitiveContains(searchText)
            let matchesCategory = selectedCategoryFilter == nil || item.category == selectedCategoryFilter
            return matchesSearch && matchesCategory
        }
    }

    var body: some View {
        VStack(spacing: 0) {
            headerSection
            Divider()
            toolbarControls
            Divider()

            if manager.isConverting || manager.processedCount > 0 {
                progressSection
                Divider()
            }

            mainContentArea
        }
        .frame(minWidth: 880, minHeight: 620)
        .sheet(item: $previewItem) { item in
            MarkdownPreviewView(item: item)
        }
    }

    // MARK: - Header Section

    private var headerSection: some View {
        HStack(spacing: 16) {
            Image(systemName: "wand.and.stars")
                .font(.system(size: 32))
                .foregroundColor(.accentColor)

            VStack(alignment: .leading, spacing: 3) {
                Text("Batch MD Converter")
                    .font(.title2)
                    .fontWeight(.bold)

                Text("Recursively converts documents, PDFs, images (OCR), and videos (Speech + OCR) to Markdown.")
                    .font(.subheadline)
                    .foregroundColor(.secondary)
            }

            Spacer()

            if let folder = manager.selectedFolderURL {
                Button(action: {
                    NSWorkspace.shared.activateFileViewerSelecting([folder])
                }) {
                    Label("Source Folder", systemImage: "folder")
                }
            }

            if manager.exportToDuplicateFolder,
               let extractFolder = manager.extractFolderURL,
               FileManager.default.fileExists(atPath: extractFolder.path) {
                Button(action: {
                    NSWorkspace.shared.activateFileViewerSelecting([extractFolder])
                }) {
                    Label("Extract Folder", systemImage: "folder.badge.gearshape")
                }
            }
        }
        .padding(.horizontal, 20)
        .padding(.vertical, 14)
        .background(Color(NSColor.windowBackgroundColor))
    }

    // MARK: - Toolbar Controls

    private var toolbarControls: some View {
        VStack(spacing: 10) {
            // Folder selector bar
            HStack(spacing: 12) {
                HStack {
                    Image(systemName: "folder.fill")
                        .foregroundColor(.accentColor)

                    if let folder = manager.selectedFolderURL {
                        Text(folder.path)
                            .font(.system(.body, design: .monospaced))
                            .lineLimit(1)
                            .truncationMode(.middle)
                    } else {
                        Text("No folder selected")
                            .foregroundColor(.secondary)
                    }

                    Spacer()
                }
                .padding(.horizontal, 10)
                .padding(.vertical, 7)
                .background(Color(NSColor.controlBackgroundColor))
                .cornerRadius(6)
                .overlay(
                    RoundedRectangle(cornerRadius: 6)
                        .stroke(Color.secondary.opacity(0.2), lineWidth: 1)
                )

                Button {
                    manager.selectFolder()
                } label: {
                    Label("Choose Folder...", systemImage: "folder.badge.plus")
                }
                .disabled(manager.isConverting)

                Button {
                    manager.scanFolder()
                } label: {
                    Label("Rescan", systemImage: "arrow.clockwise")
                }
                .disabled(manager.selectedFolderURL == nil || manager.isConverting)

                if manager.isConverting {
                    Button(role: .destructive) {
                        manager.cancelConversion()
                    } label: {
                        Label("Cancel", systemImage: "stop.fill")
                            .foregroundColor(.white)
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(.red)
                } else {
                    Button {
                        manager.startConversion()
                    } label: {
                        Label("Convert to MD", systemImage: "play.fill")
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(manager.items.isEmpty)
                }
            }

            // Extract folder destination banner when active
            if manager.exportToDuplicateFolder, let extractFolder = manager.extractFolderURL {
                HStack(spacing: 8) {
                    Image(systemName: "folder.badge.gearshape")
                        .foregroundColor(.blue)

                    VStack(alignment: .leading, spacing: 2) {
                        Text("Destination: Separate duplicate folder structure (no source files copied)")
                            .font(.caption)
                            .fontWeight(.semibold)

                        Text(extractFolder.path)
                            .font(.system(.caption2, design: .monospaced))
                            .foregroundColor(.secondary)
                            .lineLimit(1)
                            .truncationMode(.middle)
                    }

                    Spacer()

                    if FileManager.default.fileExists(atPath: extractFolder.path) {
                        Button {
                            NSWorkspace.shared.activateFileViewerSelecting([extractFolder])
                        } label: {
                            Label("Open in Finder", systemImage: "arrow.up.forward.app")
                                .font(.caption)
                        }
                        .buttonStyle(.link)
                    }
                }
                .padding(.horizontal, 10)
                .padding(.vertical, 6)
                .background(Color.blue.opacity(0.08))
                .cornerRadius(6)
            }

            // Options & Filter toggles
            VStack(alignment: .leading, spacing: 8) {
                // Row 1: Target Folder & Filter categories
                HStack(spacing: 16) {
                    // Duplicate folder option with checkmark
                    Toggle(isOn: $manager.exportToDuplicateFolder) {
                        Label("Create duplicate folder with suffix 'MD extract'", systemImage: "arrow.triangle.branch")
                            .fontWeight(manager.exportToDuplicateFolder ? .medium : .regular)
                    }
                    .onChange(of: manager.exportToDuplicateFolder) {
                        manager.scanFolder()
                    }
                    .help("Does not modify the source folder. Creates a mirror folder suffixed with 'MD extract' copying the whole folder structure with only MD files.")

                    Divider()
                        .frame(height: 16)

                    Toggle("Include Subfolders", isOn: $manager.includeSubfolders)
                        .onChange(of: manager.includeSubfolders) {
                            manager.scanFolder()
                        }

                    Toggle("Overwrite Existing .md", isOn: $manager.overwriteExisting)

                    Divider()
                        .frame(height: 16)

                    Text("Convert:")
                        .font(.caption)
                        .foregroundColor(.secondary)

                    Toggle("Docs", isOn: $manager.processDocuments)
                        .onChange(of: manager.processDocuments) { manager.scanFolder() }

                    Toggle("PDFs", isOn: $manager.processPDFs)
                        .onChange(of: manager.processPDFs) { manager.scanFolder() }

                    Toggle("Images", isOn: $manager.processImages)
                        .onChange(of: manager.processImages) { manager.scanFolder() }

                    Toggle("Videos", isOn: $manager.processVideos)
                        .onChange(of: manager.processVideos) { manager.scanFolder() }

                    Spacer()
                }
                .font(.caption)

                // Row 2: Suffix for search / filter
                HStack(spacing: 10) {
                    Toggle(isOn: $manager.addCustomSuffix) {
                        Label("Add filter suffix for search/cleanup:", systemImage: "line.3.horizontal.decrease.circle")
                            .fontWeight(manager.addCustomSuffix ? .medium : .regular)
                    }
                    .help("Appends a suffix to each created Markdown file so you can easily filter, search, or batch delete them later in macOS Finder or Spotlight.")

                    if manager.addCustomSuffix {
                        HStack(spacing: 6) {
                            TextField("_converted", text: $manager.customSuffix)
                                .textFieldStyle(.roundedBorder)
                                .frame(width: 140)
                                .disabled(manager.isConverting)

                            let effective = manager.customSuffix.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? "_converted" : manager.customSuffix.trimmingCharacters(in: .whitespacesAndNewlines)
                            Text("Example: filename\(effective).md")
                                .foregroundColor(.secondary)
                                .italic()
                        }
                    } else {
                        Text("Append a suffix (e.g. _converted) to newly created files to search or filter them in Finder")
                            .foregroundColor(.secondary.opacity(0.8))
                    }

                    Spacer()
                }
                .font(.caption)
            }
        }
        .padding(.horizontal, 20)
        .padding(.vertical, 12)
        .background(Color(NSColor.controlBackgroundColor).opacity(0.5))
    }

    // MARK: - Progress Section

    private var progressSection: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                VStack(alignment: .leading, spacing: 3) {
                    if manager.isConverting {
                        HStack(spacing: 8) {
                            ProgressView()
                                .scaleEffect(0.7)
                                .frame(width: 14, height: 14)

                            Text(manager.currentFileName.isEmpty ? "Converting..." : "Analyzing: \(manager.currentFileName)")
                                .font(.headline)
                                .lineLimit(1)
                        }

                        Text(manager.currentStepDescription.isEmpty ? "Please wait..." : manager.currentStepDescription)
                            .font(.caption)
                            .foregroundColor(.secondary)
                            .lineLimit(1)
                    } else {
                        HStack(spacing: 6) {
                            Image(systemName: "checkmark.seal.fill")
                                .foregroundColor(.green)
                            Text("Batch Conversion Complete")
                                .font(.headline)
                        }

                        if manager.exportToDuplicateFolder, let dest = manager.extractFolderURL {
                            Text("All Markdown files written to: \(dest.lastPathComponent)")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        } else {
                            Text("Finished processing all selected files.")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                    }
                }

                Spacer()

                // Progress percentage
                Text("\(manager.processedCount) / \(manager.items.count) files (\(Int(manager.progress * 100))%)")
                    .font(.system(.subheadline, design: .monospaced))
                    .foregroundColor(.secondary)
            }

            ProgressView(value: manager.progress)
                .progressViewStyle(.linear)

            // Status metrics badges
            HStack(spacing: 16) {
                metricBadge(label: "Found", count: manager.items.count, color: .primary)
                metricBadge(label: "Converted", count: manager.successCount, color: .green)
                metricBadge(label: "Skipped", count: manager.skippedCount, color: .orange)
                metricBadge(label: "Failed", count: manager.failedCount, color: .red)

                Spacer()
            }
        }
        .padding(.horizontal, 20)
        .padding(.vertical, 14)
        .background(Color(NSColor.windowBackgroundColor))
    }

    private func metricBadge(label: String, count: Int, color: Color) -> some View {
        HStack(spacing: 5) {
            Text(label + ":")
                .foregroundColor(.secondary)
            Text("\(count)")
                .fontWeight(.bold)
                .foregroundColor(color)
        }
        .font(.caption)
        .padding(.horizontal, 8)
        .padding(.vertical, 3)
        .background(Color(NSColor.controlBackgroundColor))
        .cornerRadius(5)
    }

    // MARK: - Main Content Area

    private var mainContentArea: some View {
        VStack(spacing: 0) {
            if manager.selectedFolderURL == nil {
                emptyFolderPlaceholder
            } else if manager.items.isEmpty {
                emptyItemsPlaceholder
            } else {
                itemsListHeader
                Divider()
                itemsList
            }
        }
    }

    // MARK: - Items List & Table

    private var itemsListHeader: some View {
        HStack {
            HStack(spacing: 6) {
                Image(systemName: "magnifyingglass")
                    .foregroundColor(.secondary)
                TextField("Search files...", text: $searchText)
                    .textFieldStyle(.plain)
                if !searchText.isEmpty {
                    Button {
                        searchText = ""
                    } label: {
                        Image(systemName: "xmark.circle.fill")
                            .foregroundColor(.secondary)
                    }
                    .buttonStyle(.plain)
                }
            }
            .padding(.horizontal, 8)
            .padding(.vertical, 5)
            .background(Color(NSColor.controlBackgroundColor))
            .cornerRadius(6)
            .frame(maxWidth: 260)

            Spacer()

            // Category filter pills
            HStack(spacing: 6) {
                filterPill(title: "All", category: nil)
                ForEach(FileCategory.allCases.filter { $0 != .unsupported }) { category in
                    filterPill(title: category.rawValue, category: category)
                }
            }
        }
        .padding(.horizontal, 20)
        .padding(.vertical, 8)
        .background(Color(NSColor.controlBackgroundColor).opacity(0.3))
    }

    private func filterPill(title: String, category: FileCategory?) -> some View {
        Button {
            selectedCategoryFilter = category
        } label: {
            Text(title)
                .font(.caption)
                .padding(.horizontal, 10)
                .padding(.vertical, 4)
                .background(selectedCategoryFilter == category ? Color.accentColor : Color(NSColor.controlBackgroundColor))
                .foregroundColor(selectedCategoryFilter == category ? .white : .primary)
                .cornerRadius(12)
        }
        .buttonStyle(.plain)
    }

    private var itemsList: some View {
        List {
            ForEach(filteredItems) { item in
                itemRow(item: item)
            }
        }
        .listStyle(.inset(alternatesRowBackgrounds: true))
    }

    private func itemRow(item: ConversionItem) -> some View {
        HStack(spacing: 12) {
            // Category Icon
            Image(systemName: item.isExistingMD ? "doc.badge.arrow.up" : item.category.systemImage)
                .font(.title3)
                .foregroundColor(item.isExistingMD ? .secondary : .accentColor)
                .frame(width: 28)

            // File Name & Path
            VStack(alignment: .leading, spacing: 3) {
                HStack(spacing: 8) {
                    Text(item.sourceURL.lastPathComponent)
                        .font(.body)
                        .fontWeight(.medium)

                    Image(systemName: "arrow.right")
                        .font(.caption2)
                        .foregroundColor(.secondary)

                    Text(item.targetMDURL.lastPathComponent)
                        .font(.caption)
                        .foregroundColor(.secondary)

                    if item.isExistingMD {
                        Text("Existing MD")
                            .font(.caption2)
                            .padding(.horizontal, 5)
                            .padding(.vertical, 1)
                            .background(Color.secondary.opacity(0.15))
                            .cornerRadius(4)
                    }
                }

                Text(relativeDisplayPath(for: item))
                    .font(.caption2)
                    .foregroundColor(.secondary)
                    .lineLimit(1)
            }

            Spacer()

            // Status message
            VStack(alignment: .trailing, spacing: 2) {
                HStack(spacing: 5) {
                    if item.status == .processing {
                        ProgressView()
                            .scaleEffect(0.6)
                            .frame(width: 12, height: 12)
                    } else {
                        Image(systemName: item.status.systemIcon)
                            .foregroundColor(item.status.iconColor)
                    }

                    Text(item.status.title)
                        .font(.caption)
                        .fontWeight(.semibold)
                        .foregroundColor(item.status.iconColor)
                }

                Text(item.detailedProgress)
                    .font(.caption2)
                    .foregroundColor(.secondary)
                    .lineLimit(1)
            }
            .frame(minWidth: 220, alignment: .trailing)

            // Action buttons
            HStack(spacing: 6) {
                if item.status == .completed {
                    Button {
                        previewItem = item
                    } label: {
                        Image(systemName: "eye")
                    }
                    .help("Preview Markdown")
                }

                Button {
                    let target = FileManager.default.fileExists(atPath: item.targetMDURL.path)
                        ? item.targetMDURL
                        : item.sourceURL
                    NSWorkspace.shared.activateFileViewerSelecting([target])
                } label: {
                    Image(systemName: "folder")
                }
                .help("Reveal in Finder")
            }
            .buttonStyle(.plain)
            .padding(.leading, 4)
        }
        .padding(.vertical, 4)
    }

    private func relativeDisplayPath(for item: ConversionItem) -> String {
        guard let folderURL = manager.selectedFolderURL else { return item.sourceURL.path }
        let rel = manager.relativePath(of: item.sourceURL, relativeTo: folderURL)
        if manager.exportToDuplicateFolder, let extractFolder = manager.extractFolderURL {
            let destRel = manager.relativePath(of: item.targetMDURL, relativeTo: extractFolder)
            return "\(rel)  →  [\(extractFolder.lastPathComponent)/\(destRel)]"
        }
        return "\(rel)  →  \(item.targetMDURL.lastPathComponent)"
    }

    // MARK: - Placeholders

    private var emptyFolderPlaceholder: some View {
        VStack(spacing: 16) {
            Image(systemName: "folder.badge.gearshape")
                .font(.system(size: 64))
                .foregroundColor(.secondary.opacity(0.6))

            Text("Select a Folder to Begin")
                .font(.title2)
                .fontWeight(.semibold)

            Text("Choose a folder containing documents, PDFs, images, or videos.\nAll files in the folder and its subfolders will be scanned and converted to Markdown files.")
                .font(.body)
                .foregroundColor(.secondary)
                .multilineTextAlignment(.center)
                .frame(maxWidth: 480)

            Button {
                manager.selectFolder()
            } label: {
                Label("Select Folder...", systemImage: "folder.badge.plus")
                    .padding(.horizontal, 12)
                    .padding(.vertical, 6)
            }
            .buttonStyle(.borderedProminent)
            .controlSize(.large)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .padding(40)
    }

    private var emptyItemsPlaceholder: some View {
        VStack(spacing: 12) {
            Image(systemName: "doc.badge.magnifyingglass")
                .font(.system(size: 48))
                .foregroundColor(.secondary.opacity(0.6))

            Text("No Convertable Files Found")
                .font(.headline)

            Text("The selected folder does not contain any supported documents, PDFs, images, or videos,\nor all matching file categories are currently disabled.")
                .font(.caption)
                .foregroundColor(.secondary)
                .multilineTextAlignment(.center)
                .frame(maxWidth: 400)

            Button("Rescan Folder") {
                manager.scanFolder()
            }
            .buttonStyle(.bordered)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .padding(40)
    }
}
