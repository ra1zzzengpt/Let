package dev.homelet.licenseheader

import com.intellij.openapi.application.ApplicationManager
import com.intellij.openapi.application.ReadAction
import com.intellij.openapi.command.WriteCommandAction
import com.intellij.openapi.fileEditor.FileDocumentManager
import com.intellij.openapi.progress.ProgressIndicator
import com.intellij.openapi.progress.ProgressManager
import com.intellij.openapi.progress.Task
import com.intellij.openapi.project.Project
import com.intellij.openapi.roots.ProjectFileIndex
import com.intellij.openapi.roots.ProjectRootManager
import com.intellij.openapi.ui.Messages
import com.intellij.openapi.vfs.LocalFileSystem
import com.intellij.openapi.vfs.VfsUtilCore
import com.intellij.openapi.vfs.VirtualFile
import com.intellij.openapi.vfs.VirtualFileVisitor

data class ProjectApplyRequest(
    val template: String,
    val extensions: Set<String>,
    val replaceExisting: Boolean,
)

data class ProjectApplyResult(
    val applied: Int,
    val skipped: Int,
    val failed: Int,
    val sampleFailures: List<String>,
)

object ProjectHeaderApplicator {

    private val skippedDirs = setOf(
        ".git", ".gradle", ".idea", ".intellijPlatform", "build", "out", "target",
        "node_modules", ".kotlin", ".cache", ".venv", "venv", "__pycache__",
    )

    fun parseExtensions(input: String): Set<String> = input
        .split(',', ';', ' ', '\n', '\t')
        .map { it.trim().removePrefix("*.").removePrefix(".").lowercase() }
        .filter { it.isNotEmpty() }
        .toSet()

    fun apply(project: Project, request: ProjectApplyRequest) {
        val files = ReadAction.compute<List<VirtualFile>, RuntimeException> { collectFiles(project, request.extensions) }
        if (files.isEmpty()) {
            Messages.showInfoMessage(
                project,
                "No matching files found for extensions: ${request.extensions.joinToString(", ")}",
                "License Header",
            )
            return
        }

        ProgressManager.getInstance().run(object : Task.Modal(project, "Applying License Header", true) {
            private var result = ProjectApplyResult(0, 0, 0, emptyList())

            override fun run(indicator: ProgressIndicator) {
                indicator.isIndeterminate = false
                val documentManager = FileDocumentManager.getInstance()
                var applied = 0
                var skipped = 0
                var failed = 0
                val failures = mutableListOf<String>()

                for ((index, file) in files.withIndex()) {
                    indicator.checkCanceled()
                    indicator.fraction = index.toDouble() / files.size.toDouble()
                    indicator.text2 = file.path

                    val outcome = applyToFile(project, documentManager, file, request)
                    when (outcome) {
                        ApplyOutcome.APPLIED -> applied++
                        ApplyOutcome.SKIPPED -> skipped++
                        is ApplyOutcome.FAILED -> {
                            failed++
                            if (failures.size < 5) failures += "${file.name}: ${outcome.reason}"
                        }
                    }
                }

                result = ProjectApplyResult(applied, skipped, failed, failures)
            }

            override fun onSuccess() {
                val message = buildString {
                    append("Applied: ${result.applied}")
                    append("\nSkipped: ${result.skipped}")
                    if (result.failed > 0) {
                        append("\nFailed: ${result.failed}")
                        if (result.sampleFailures.isNotEmpty()) {
                            append("\n\n")
                            append(result.sampleFailures.joinToString("\n"))
                        }
                    }
                }
                Messages.showInfoMessage(project, message, "License Header")
            }
        })
    }

    private sealed interface ApplyOutcome {
        data object APPLIED : ApplyOutcome
        data object SKIPPED : ApplyOutcome
        data class FAILED(val reason: String) : ApplyOutcome
    }

    private fun collectFiles(project: Project, extensions: Set<String>): List<VirtualFile> {
        val index = ProjectFileIndex.getInstance(project)
        val roots = ProjectRootManager.getInstance(project).contentRootsFromAllModules.toList().ifEmpty {
            project.basePath?.let { listOfNotNull(LocalFileSystem.getInstance().findFileByPath(it)) }.orEmpty()
        }
        val seen = LinkedHashSet<String>()
        val files = mutableListOf<VirtualFile>()

        for (root in roots) {
            VfsUtilCore.visitChildrenRecursively(root, object : VirtualFileVisitor<Void>() {
                override fun visitFile(file: VirtualFile): Boolean {
                    if (file.isDirectory) {
                        return file.name !in skippedDirs && !file.name.startsWith(".") || file.name == ".github"
                    }
                    if (!file.isValid || !index.isInContent(file)) return true
                    val ext = file.extension?.lowercase() ?: return true
                    if (ext !in extensions) return true
                    if (seen.add(file.path)) files += file
                    return true
                }
            })
        }
        return files
    }

    private fun applyToFile(
        project: Project,
        documentManager: FileDocumentManager,
        file: VirtualFile,
        request: ProjectApplyRequest,
    ): ApplyOutcome {
        if (!file.isWritable) return ApplyOutcome.SKIPPED

        val style = CommentStyles.detect(project, file).style ?: return ApplyOutcome.SKIPPED
        val variables = LicenseVariableFactory.forFile(project, file)
        val header = HeaderRenderer.render(request.template, style, variables)
        if (header.isBlank()) return ApplyOutcome.SKIPPED

        val document = ReadAction.compute<com.intellij.openapi.editor.Document?, RuntimeException> {
            documentManager.getDocument(file)
        } ?: return ApplyOutcome.SKIPPED

        if (!document.isWritable) return ApplyOutcome.SKIPPED

        val original = document.text
        val start = HeaderPlacement.insertionOffset(original)
        var end = start
        if (request.replaceExisting) {
            TopComment.find(original, start, style)?.let { end = it.end }
        }

        val leadingNewline = if (
            start > 0 &&
            start <= original.length &&
            original[start - 1] != '\n' &&
            original[start - 1] != '\r' &&
            original[start - 1] != '\uFEFF'
        ) "\n" else ""

        val insertion = leadingNewline + header
        if (insertion == original.substring(start, end)) return ApplyOutcome.SKIPPED

        return try {
            var done = false
            ApplicationManager.getApplication().invokeAndWait {
                WriteCommandAction.runWriteCommandAction(project, "Insert License Header", null, {
                    if (document.isWritable) {
                        document.replaceString(start, end, insertion)
                        documentManager.saveDocument(document)
                        done = true
                    }
                })
            }
            if (done) ApplyOutcome.APPLIED else ApplyOutcome.SKIPPED
        } catch (e: Exception) {
            ApplyOutcome.FAILED(e.message ?: "unknown error")
        }
    }
}
