package dev.homelet.dockerbuild

import com.intellij.openapi.actionSystem.ActionUpdateThread
import com.intellij.openapi.actionSystem.AnAction
import com.intellij.openapi.actionSystem.AnActionEvent
import com.intellij.openapi.actionSystem.Presentation
import com.intellij.openapi.application.ModalityState
import com.intellij.openapi.application.ReadAction
import com.intellij.openapi.project.Project
import com.intellij.openapi.ui.Messages
import com.intellij.util.concurrency.AppExecutorUtil
import org.jetbrains.plugins.terminal.TerminalToolWindowManager

class DockerBuildAction : AnAction() {

    override fun getActionUpdateThread(): ActionUpdateThread = ActionUpdateThread.BGT

    override fun update(event: AnActionEvent) {
        val project = event.project
        val hasProject = project != null && !project.isDefault && !project.isDisposed
        val hasDockerfile = hasProject && DockerProjectDetector.hasDockerfile(project)
        applyPresentation(event.presentation, hasProject = hasProject, hasDockerfile = hasDockerfile)
    }

    override fun actionPerformed(event: AnActionEvent) {
        val project = event.project ?: return
        ReadAction.nonBlocking<List<Dockerfile>> { DockerProjectDetector.findDockerfiles(project) }
            .inSmartMode(project)
            .expireWith(project)
            .finishOnUiThread(ModalityState.defaultModalityState()) { files -> showBuildDialog(project, files) }
            .submit(AppExecutorUtil.getAppExecutorService())
    }

    private fun showBuildDialog(project: Project, files: List<Dockerfile>) {
        if (files.isEmpty()) {
            Messages.showInfoMessage(
                project,
                "No ${DockerProjectDetector.DOCKERFILE_NAME} found in the project.",
                "Docker Build",
            )
            return
        }

        try {
            val dialog = DockerBuildDialog(
                project,
                files,
                DockerBuildCommand.suggestTag(project.name),
            )
            if (!dialog.showAndGet()) {
                return
            }

            val context = dialog.buildContext
            val command = DockerBuildCommand.buildCommand(
                tag = dialog.selectedTag,
                push = dialog.shouldPush,
                useSudo = dialog.useSudo,
                dockerfile = context.dockerfile,
            )
            val terminalManager = TerminalToolWindowManager.getInstance(project)
            val widget = terminalManager.createShellWidget(
                context.directory.toString(),
                "Docker Build",
                true,
                true,
            )
            widget.sendCommandToExecute(command)
        } catch (error: Exception) {
            Messages.showErrorDialog(
                project,
                "Could not start Docker build in Terminal: ${error.message}",
                "Docker Build",
            )
        }
    }

    companion object {
        internal fun applyPresentation(
            presentation: Presentation,
            hasProject: Boolean,
            hasDockerfile: Boolean,
        ) {
            presentation.isVisible = hasProject
            presentation.isEnabled = hasProject && hasDockerfile
            presentation.description = if (hasProject && hasDockerfile) {
                "Build the project image with an optional tag, sudo toggle, and push it after a successful build"
            } else {
                "Requires a ${DockerProjectDetector.DOCKERFILE_NAME} in the project"
            }
        }
    }
}
