import SwiftUI
import AppKit

struct MarkdownPreviewView: View {
    let item: ConversionItem
    @Environment(\.dismiss) private var dismiss
    @State private var markdownContent: String = ""
    @State private var copied: Bool = false

    var body: some View {
        VStack(spacing: 0) {
            // Header
            HStack {
                Label {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(item.targetMDURL.lastPathComponent)
                            .font(.headline)
                        Text(item.targetMDURL.path)
                            .font(.caption)
                            .foregroundColor(.secondary)
                            .lineLimit(1)
                            .truncationMode(.middle)
                    }
                } icon: {
                    Image(systemName: "doc.plaintext")
                        .font(.title2)
                        .foregroundColor(.accentColor)
                }

                Spacer()

                Button {
                    NSPasteboard.general.clearContents()
                    NSPasteboard.general.setString(markdownContent, forType: .string)
                    copied = true
                    DispatchQueue.main.asyncAfter(deadline: .now() + 2) {
                        copied = false
                    }
                } label: {
                    Label(copied ? "Copied!" : "Copy", systemImage: copied ? "checkmark" : "doc.on.doc")
                }

                Button {
                    NSWorkspace.shared.activateFileViewerSelecting([item.targetMDURL])
                } label: {
                    Label("Reveal", systemImage: "folder")
                }

                Button("Done") {
                    dismiss()
                }
                .keyboardShortcut(.defaultAction)
            }
            .padding()
            .background(Color(NSColor.windowBackgroundColor))

            Divider()

            // Content Viewer
            ScrollView {
                Text(markdownContent.isEmpty ? "*Loading content...*" : markdownContent)
                    .font(.system(.body, design: .monospaced))
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .textSelection(.enabled)
                    .padding()
            }
            .background(Color(NSColor.textBackgroundColor))
        }
        .frame(minWidth: 650, minHeight: 450)
        .onAppear {
            loadContent()
        }
    }

    private func loadContent() {
        if let content = try? String(contentsOf: item.targetMDURL, encoding: .utf8) {
            self.markdownContent = content
        } else {
            self.markdownContent = "*Could not read markdown file from disk.*"
        }
    }
}
