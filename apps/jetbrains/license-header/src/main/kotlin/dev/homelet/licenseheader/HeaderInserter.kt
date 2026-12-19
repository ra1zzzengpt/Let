package dev.homelet.licenseheader

import com.intellij.openapi.command.WriteCommandAction
import com.intellij.openapi.editor.Editor
import com.intellij.openapi.editor.ScrollType
import com.intellij.openapi.project.Project
import com.intellij.openapi.vfs.VirtualFile

object HeaderInserter {

    fun insert(
        project: Project,
        editor: Editor,
        file: VirtualFile,
        template: String,
        replaceTopComment: Boolean,
    ): Boolean {
        val document = editor.document
        if (!document.isWritable) return false

        val style = CommentStyles.detect(project, file).style ?: return false
        val variables = LicenseVariableFactory.forFile(project, file)
        val header = HeaderRenderer.render(template, style, variables)
        if (header.isBlank()) return false

        val original = document.text
        val start = HeaderPlacement.insertionOffset(original)
        var end = start

        if (replaceTopComment) {
            TopComment.find(original, start, style)?.let { range ->
                end = range.end
            }
        }

        val leadingNewline = if (
            start > 0 &&
            start <= original.length &&
            original[start - 1] != '\n' &&
            original[start - 1] != '\r' &&
            original[start - 1] != '\uFEFF'
        ) {
            "\n"
        } else {
            ""
        }
        val insertion = leadingNewline + header

        WriteCommandAction.runWriteCommandAction(project, "Insert License Header", null, {
            document.replaceString(start, end, insertion)
        })
        editor.caretModel.moveToOffset(start + insertion.length)
        editor.scrollingModel.scrollToCaret(ScrollType.MAKE_VISIBLE)
        return true
    }
}
