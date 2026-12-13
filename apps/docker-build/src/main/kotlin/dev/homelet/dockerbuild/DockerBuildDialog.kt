package dev.homelet.dockerbuild

import com.intellij.ide.util.PropertiesComponent
import com.intellij.openapi.project.Project
import com.intellij.openapi.ui.DialogWrapper
import com.intellij.openapi.ui.ValidationInfo
import com.intellij.ui.DocumentAdapter
import com.intellij.ui.components.JBLabel
import com.intellij.ui.components.JBTextField
import com.intellij.util.ui.FormBuilder
import java.awt.Dimension
import javax.swing.JCheckBox
import javax.swing.JComponent
import javax.swing.event.DocumentEvent

/**
 * Asks for an optional image tag, whether to run docker with sudo,
 * and whether to push the image after a successful build.
 */
class DockerBuildDialog(
    project: Project,
    suggestedTag: String,
) : DialogWrapper(project, true) {

    private val properties = PropertiesComponent.getInstance(project)
    private val tagField = JBTextField().apply {
        text = properties.getValue(LAST_TAG_KEY) ?: suggestedTag
        columns = 32
    }
    private val sudoCheckBox = JCheckBox("Run with sudo").apply {
        toolTipText = "Prefixes docker commands with sudo (required when the user is not in the docker group)"
        isSelected = properties.getBoolean(SUDO_KEY, true)
    }
    private val pushCheckBox = JCheckBox("Push the image after a successful build").apply {
        toolTipText = "Adds `&& docker push <tag>` so the push runs only when the build succeeds"
    }

    init {
        title = "Docker Build"
        setOKButtonText("Build")
        tagField.document.addDocumentListener(object : DocumentAdapter() {
            override fun textChanged(event: DocumentEvent) {
                updatePushAvailability()
            }
        })
        pushCheckBox.isSelected = properties.getBoolean(PUSH_KEY, false)
        updatePushAvailability()
        init()
    }

    val selectedTag: String?
        get() = tagField.text.trim().ifEmpty { null }

    val shouldPush: Boolean
        get() = pushCheckBox.isSelected && selectedTag != null

    val useSudo: Boolean
        get() = sudoCheckBox.isSelected

    override fun createCenterPanel(): JComponent = FormBuilder.createFormBuilder()
        .addLabeledComponent("Image &tag:", tagField)
        .addComponentToRightColumn(
            JBLabel(
                "<html>Leave empty to build the image without a tag.</html>",
            ).apply {
                font = font.deriveFont(font.size2D - 1f)
            },
        )
        .addVerticalGap(12)
        .addComponent(sudoCheckBox)
        .addComponent(pushCheckBox)
        .panel
        .apply {
            preferredSize = Dimension(440, preferredSize.height)
        }

    override fun doValidate(): ValidationInfo? {
        val tag = selectedTag
        if (tag != null && !DockerBuildCommand.isValidTag(tag)) {
            return ValidationInfo(
                "Enter a valid image tag, for example my-app:latest",
                tagField,
            )
        }
        if (pushCheckBox.isSelected && tag == null) {
            return ValidationInfo("Enter a tag to push the image", tagField)
        }
        return null
    }

    override fun doOKAction() {
        selectedTag?.let { properties.setValue(LAST_TAG_KEY, it) }
        properties.setValue(SUDO_KEY, sudoCheckBox.isSelected)
        properties.setValue(PUSH_KEY, pushCheckBox.isSelected)
        super.doOKAction()
    }

    private fun updatePushAvailability() {
        val hasTag = selectedTag != null
        pushCheckBox.isEnabled = hasTag
        if (!hasTag) {
            pushCheckBox.isSelected = false
        }
    }

    private companion object {
        const val LAST_TAG_KEY = "DockerBuild.lastTag"
        const val SUDO_KEY = "DockerBuild.useSudo"
        const val PUSH_KEY = "DockerBuild.pushAfterBuild"
    }
}
