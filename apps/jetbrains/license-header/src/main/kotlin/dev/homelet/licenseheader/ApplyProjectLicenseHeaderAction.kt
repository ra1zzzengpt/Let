package dev.homelet.licenseheader

import com.intellij.openapi.actionSystem.ActionUpdateThread
import com.intellij.openapi.actionSystem.AnAction
import com.intellij.openapi.actionSystem.AnActionEvent
import com.intellij.openapi.project.DumbAware
import com.intellij.openapi.ui.Messages

class ApplyProjectLicenseHeaderAction : AnAction(), DumbAware {

    override fun getActionUpdateThread(): ActionUpdateThread = ActionUpdateThread.BGT

    override fun update(event: AnActionEvent) {
        event.presentation.isEnabledAndVisible = event.project != null
    }

    override fun actionPerformed(event: AnActionEvent) {
        val project = event.project ?: return

        val dialog = LicenseHeaderDialog(project = project, file = null, projectMode = true)
        if (!dialog.showAndGet()) return

        val extensions = ProjectHeaderApplicator.parseExtensions(dialog.extensionsText)
        if (extensions.isEmpty()) {
            Messages.showWarningDialog(project, "Enter at least one file extension.", "License Header")
            return
        }

        val confirm = Messages.showYesNoDialog(
            project,
            "Apply this license header to all project files with extensions:\n${extensions.joinToString(", ")}\n\nThis will modify matching files in the project content roots.",
            "Apply License Header to Project",
            Messages.getWarningIcon(),
        )
        if (confirm != Messages.YES) return

        ProjectHeaderApplicator.apply(
            project,
            ProjectApplyRequest(
                template = dialog.headerTemplate,
                extensions = extensions,
                replaceExisting = dialog.replaceExisting,
            ),
        )
    }
}
