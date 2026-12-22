package dev.homelet.dockerbuild

import com.intellij.ide.util.PropertiesComponent
import com.intellij.openapi.project.Project
import com.intellij.openapi.ui.ComboBox
import com.intellij.openapi.ui.DialogWrapper
import com.intellij.openapi.ui.ValidationInfo
import com.intellij.ui.DocumentAdapter
import com.intellij.ui.SimpleListCellRenderer
import com.intellij.ui.components.JBTextField
import com.intellij.util.ui.FilePathSplittingPolicy
import com.intellij.util.ui.FormBuilder
import com.intellij.util.ui.JBUI
import java.io.File
import javax.swing.JCheckBox
import javax.swing.JComponent
import javax.swing.event.DocumentEvent

/**
 * Asks for a Dockerfile, an optional image tag, whether to run docker with sudo,
 * and whether to push the image after a successful build.
 */
internal class DockerBuildDialog(
    project: Project,
    private val dockerfiles: List<Dockerfile>,
    suggestedTag: String,
) : DialogWrapper(project, true) {

    private val properties = PropertiesComponent.getInstance(project)
    private val dockerfileBox = ComboBox(dockerfiles.map { it.displayPath }.toTypedArray()).apply {
        setMinimumAndPreferredWidth(JBUI.scale(420))
        maximumRowCount = 8
        renderer = SimpleListCellRenderer.create<String> { label, path, _ ->
            label.text = FilePathSplittingPolicy.SPLIT_BY_SEPARATOR
                .getOptimalTextForComponent(File(path), label, JBUI.scale(380))
            label.toolTipText = path
        }
        toolTipText = selectedItem as String
        addActionListener { toolTipText = selectedItem as? String }
    }
    private val tagField = JBTextField().apply {
        text = properties.getValue(LAST_TAG_KEY) ?: suggestedTag
        columns = 32
        emptyText.text = "Leave empty to build without a tag"
    }
    private val rootCheckBox = JCheckBox("Build from project root").apply {
        toolTipText = "Use the project root as the build context and pass the selected Dockerfile with -f"
        isEnabled = dockerfiles.first().projectRoot != null
        isSelected = isEnabled && properties.getBoolean(ROOT_KEY, false)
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
        isResizable = false
        setSize(JBUI.scale(600), JBUI.scale(320))
    }

    val buildContext: DockerBuildContext
        get() = dockerfiles[dockerfileBox.selectedIndex].buildContext(rootCheckBox.isSelected)

    val selectedTag: String?
        get() = tagField.text.trim().ifEmpty { null }

    val shouldPush: Boolean
        get() = pushCheckBox.isSelected && selectedTag != null

    val useSudo: Boolean
        get() = sudoCheckBox.isSelected

    override fun createCenterPanel(): JComponent = FormBuilder.createFormBuilder()
        .apply {
            if (dockerfiles.size > 1) {
                addLabeledComponent("&Dockerfile:", dockerfileBox)
            }
        }
        .addLabeledComponent("Image &tag:", tagField)
        .addVerticalGap(8)
        .addComponent(rootCheckBox)
        .addComponent(sudoCheckBox)
        .addComponent(pushCheckBox)
        .panel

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
        if (rootCheckBox.isEnabled) properties.setValue(ROOT_KEY, rootCheckBox.isSelected)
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
        const val ROOT_KEY = "DockerBuild.fromProjectRoot"
        const val SUDO_KEY = "DockerBuild.useSudo"
        const val PUSH_KEY = "DockerBuild.pushAfterBuild"
    }
}
