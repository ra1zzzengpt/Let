package dev.homelet.licenseheader

import com.intellij.openapi.actionSystem.ActionUpdateThread
import com.intellij.openapi.actionSystem.AnAction
import com.intellij.openapi.actionSystem.AnActionEvent
import com.intellij.openapi.actionSystem.CommonDataKeys
import com.intellij.openapi.fileEditor.FileDocumentManager
import com.intellij.openapi.fileEditor.FileEditorManager
import com.intellij.openapi.fileEditor.OpenFileDescriptor
import com.intellij.openapi.project.DumbAware
import com.intellij.openapi.ui.Messages
import com.intellij.openapi.vfs.VirtualFile

class LicenseHeaderAction : AnAction(), DumbAware {

    override fun getActionUpdateThread(): ActionUpdateThread = ActionUpdateThread.BGT

    override fun update(event: AnActionEvent) {
        event.presentation.isEnabled = event.project != null
    }

    override fun actionPerformed(event: AnActionEvent) {
        val project = event.project ?: return
        val fileManager = FileEditorManager.getInstance(project)
        val documentManager = FileDocumentManager.getInstance()

        val editorFromEvent = event.getData(CommonDataKeys.EDITOR)
        val fileFromEvent = event.getData(CommonDataKeys.VIRTUAL_FILE)

        // In the toolbar the data context may contain only the file, or nothing at
        // all. Fall back to the editor area so the button keeps working there.
        val targetFile = when {
            editorFromEvent != null -> documentManager.getFile(editorFromEvent.document)
            fileFromEvent != null -> fileFromEvent
            else -> fileManager.selectedTextEditor?.let { documentManager.getFile(it.document) }
        }

        if (targetFile == null || !targetFile.isValid || targetFile.isDirectory) {
            Messages.showInfoMessage(project, "Open a file in the editor first.", "License Header")
            return
        }

        var editor = editorFromEvent?.takeIf { documentManager.getFile(it.document) == targetFile }
            ?: fileManager.selectedTextEditor?.takeIf { documentManager.getFile(it.document) == targetFile }

        if (editor == null) {
            editor = fileManager.openTextEditor(OpenFileDescriptor(project, targetFile), true)
        }

        if (editor == null) {
            Messages.showInfoMessage(project, "The selected file cannot be opened in a text editor.", "License Header")
            return
        }

        if (!targetFile.isWritable || !editor.document.isWritable) {
            Messages.showErrorDialog(project, "This file is read-only.", "License Header")
            return
        }

        val dialog = LicenseHeaderDialog(project = project, file = targetFile, projectMode = false)
        if (!dialog.showAndGet()) return

        val inserted = try {
            HeaderInserter.insert(project, editor, targetFile, dialog.headerTemplate, dialog.replaceExisting)
        } catch (error: Exception) {
            Messages.showErrorDialog(
                project,
                "Could not insert the license header: ${error.message}",
                "License Header",
            )
            return
        }

        if (!inserted) {
            Messages.showErrorDialog(
                project,
                "Could not insert the license header. The file may be read-only or use an unsupported comment syntax.",
                "License Header",
            )
        }
    }
}
