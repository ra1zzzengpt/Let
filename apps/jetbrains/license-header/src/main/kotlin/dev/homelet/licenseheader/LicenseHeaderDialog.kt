package dev.homelet.licenseheader

import com.intellij.openapi.project.Project
import com.intellij.openapi.ui.ComboBox
import com.intellij.openapi.ui.DialogWrapper
import com.intellij.openapi.ui.Messages
import com.intellij.openapi.vfs.VirtualFile
import com.intellij.ui.components.JBTextField
import com.intellij.ui.JBColor
import com.intellij.ui.components.JBLabel
import com.intellij.ui.components.JBScrollPane
import com.intellij.ui.components.JBTextArea
import com.intellij.util.ui.JBUI
import java.awt.BorderLayout
import java.awt.Dimension
import java.awt.FlowLayout
import java.awt.Font
import java.awt.GridLayout
import javax.swing.DefaultComboBoxModel
import javax.swing.JButton
import javax.swing.JCheckBox
import javax.swing.JComponent
import javax.swing.JPanel
import javax.swing.event.DocumentEvent
import javax.swing.event.DocumentListener

class LicenseHeaderDialog(
    private val project: Project,
    private val file: VirtualFile?,
    private val projectMode: Boolean = false,
) : DialogWrapper(project, true) {

    private val service = LicensePresetService.getInstance()
    private val styleResult = file?.let { CommentStyles.detect(project, it) }
    private val variables = if (file != null) {
        LicenseVariableFactory.forFile(project, file)
    } else {
        LicenseVariables("{{YEAR}}", "{{AUTHOR}}", project.name, "{{FILE}}")
    }

    private val presetCombo = ComboBox<LicensePreset>()
    private val textArea = JBTextArea()
    private val previewArea = JBTextArea()
    private val styleLabel = JBLabel()
    private val warningLabel = JBLabel()
    private val replaceCheckBox = JCheckBox("Replace leading comment", false)
    private val extensionsField = JBTextField(service.lastProjectExtensions())
    private val saveButton = JButton("Save as...")
    private val updateButton = JButton("Update")
    private val deleteButton = JButton("Delete")

    private var updatingPresets = false

    val headerTemplate: String get() = textArea.text.trim()
    val replaceExisting: Boolean get() = replaceCheckBox.isSelected
    val extensionsText: String get() = extensionsField.text.trim()

    init {
        title = if (projectMode) "License Header - Project" else "License Header - ${file?.name.orEmpty()}"
        init()
        setOKButtonText(if (projectMode) "Apply to Project" else "Insert")
        if (!projectMode && styleResult?.canApply == false) {
            getOKAction().isEnabled = false
        }
        reloadPresets(service.lastPresetId())
    }

    override fun createCenterPanel(): JComponent {
        textArea.apply {
            rows = 12
            columns = 80
            lineWrap = true
            wrapStyleWord = true
            font = Font(Font.MONOSPACED, Font.PLAIN, JBUI.scale(13))
        }
        previewArea.apply {
            rows = 10
            columns = 80
            lineWrap = true
            wrapStyleWord = false
            isEditable = false
            font = Font(Font.MONOSPACED, Font.PLAIN, JBUI.scale(13))
        }

        textArea.document.addDocumentListener(object : DocumentListener {
            override fun insertUpdate(event: DocumentEvent) = updatePreview()
            override fun removeUpdate(event: DocumentEvent) = updatePreview()
            override fun changedUpdate(event: DocumentEvent) = updatePreview()
        })

        presetCombo.addActionListener { onPresetSelected() }
        saveButton.addActionListener { saveAsCustom() }
        updateButton.addActionListener { updateCustom() }
        deleteButton.addActionListener { deleteCustom() }

        val presetRow = JPanel(BorderLayout(8, 0))
        presetRow.add(JBLabel("Preset:"), BorderLayout.WEST)
        presetRow.add(presetCombo, BorderLayout.CENTER)

        val presetButtons = JPanel(FlowLayout(FlowLayout.RIGHT, 4, 0))
        presetButtons.add(saveButton)
        presetButtons.add(updateButton)
        presetButtons.add(deleteButton)
        presetRow.add(presetButtons, BorderLayout.EAST)

        val editors = JPanel(GridLayout(2, 1, 0, 8))
        editors.add(titledPanel("Header text (edit freely)", JBScrollPane(textArea)))
        val previewTitle = if (projectMode) "Preview (generic block comment)" else "Preview for ${file?.name.orEmpty()}"
        editors.add(titledPanel(previewTitle, JBScrollPane(previewArea)))

        if (projectMode) {
            styleLabel.text = "Project mode: applies to files matching the extensions below"
            warningLabel.text = "Files with unsupported comment syntax are skipped."
            warningLabel.foreground = JBColor.ORANGE
        } else {
            styleLabel.text = "Comment style: ${styleResult?.style?.label ?: "not available"}"
            warningLabel.text = styleResult?.warning.orEmpty()
            warningLabel.foreground = if (styleResult?.canApply != false) JBColor.ORANGE else JBColor.RED
        }

        val status = JPanel(BorderLayout(8, 0))
        status.add(styleLabel, BorderLayout.WEST)
        status.add(warningLabel, BorderLayout.CENTER)

        val hints = JPanel(BorderLayout(8, 0))
        hints.add(replaceCheckBox, BorderLayout.WEST)
        hints.add(
            JBLabel("Placeholders: {{YEAR}}, {{AUTHOR}}, {{PROJECT}}, {{FILE}}"),
            BorderLayout.EAST,
        )

        val bottomPanel = JPanel(BorderLayout(0, 4))
        bottomPanel.add(status, BorderLayout.NORTH)
        bottomPanel.add(hints, BorderLayout.CENTER)

        if (projectMode) {
            val extRow = JPanel(BorderLayout(8, 0))
            extRow.add(JBLabel("File extensions:"), BorderLayout.WEST)
            extRow.add(extensionsField, BorderLayout.CENTER)
            extRow.add(JBLabel("e.g. kt, java, py, ts"), BorderLayout.EAST)
            bottomPanel.add(extRow, BorderLayout.SOUTH)
        }

        val root = JPanel(BorderLayout(0, 8))
        root.border = JBUI.Borders.empty(12)
        root.add(presetRow, BorderLayout.NORTH)
        root.add(editors, BorderLayout.CENTER)
        root.add(bottomPanel, BorderLayout.SOUTH)
        root.preferredSize = Dimension(JBUI.scale(940), JBUI.scale(660))
        return root
    }

    override fun getPreferredFocusedComponent(): JComponent = textArea

    override fun doOKAction() {
        if (textArea.text.isBlank()) {
            Messages.showWarningDialog(project, "The license header is empty.", "License Header")
            return
        }
        if (!projectMode) {
            val result = styleResult
            if (result?.canApply != true) {
                Messages.showErrorDialog(
                    project,
                    result?.warning ?: "This file type does not support comments.",
                    "License Header",
                )
                return
            }
        } else {
            val exts = ProjectHeaderApplicator.parseExtensions(extensionsText)
            if (exts.isEmpty()) {
                Messages.showWarningDialog(project, "Enter at least one file extension.", "License Header")
                return
            }
        }
        selectedPreset()?.let { service.rememberPreset(it.id) }
        if (projectMode) service.rememberProjectExtensions(extensionsText)
        super.doOKAction()
    }

    private fun reloadPresets(selectedId: String?) {
        updatingPresets = true
        try {
            val model = DefaultComboBoxModel<LicensePreset>()
            service.allPresets().forEach { model.addElement(it) }
            presetCombo.model = model

            var index = 0
            for (i in 0 until model.size) {
                if (model.getElementAt(i).id == selectedId) {
                    index = i
                    break
                }
            }
            presetCombo.selectedIndex = index
        } finally {
            updatingPresets = false
        }
        loadSelectedPreset()
    }

    private fun onPresetSelected() {
        if (!updatingPresets) {
            loadSelectedPreset()
        }
    }

    private fun loadSelectedPreset() {
        val preset = selectedPreset() ?: return
        textArea.text = preset.text
        textArea.caretPosition = 0
        updateButton.isEnabled = !preset.builtIn
        deleteButton.isEnabled = !preset.builtIn
        updatePreview()
    }

    private fun selectedPreset(): LicensePreset? = presetCombo.selectedItem as? LicensePreset

    private fun saveAsCustom() {
        val current = selectedPreset() ?: return
        if (textArea.text.isBlank()) {
            Messages.showWarningDialog(project, "The license header is empty.", "Save License Preset")
            return
        }
        val suggested = if (current.builtIn) "${current.name} (custom)" else "${current.name} copy"
        val entered = Messages.showInputDialog(
            project,
            "Preset name:",
            "Save License Preset",
            null,
            suggested,
            null,
        )?.trim()
        if (entered.isNullOrEmpty()) return

        val preset = service.saveCustom(uniqueName(entered), textArea.text)
        reloadPresets(preset.id)
    }

    private fun updateCustom() {
        val current = selectedPreset() ?: return
        if (current.builtIn) return
        if (textArea.text.isBlank()) {
            Messages.showWarningDialog(project, "The license header is empty.", "Update License Preset")
            return
        }

        val updated = service.updateCustom(current.id, textArea.text) ?: return
        reloadPresets(updated.id)
    }

    private fun deleteCustom() {
        val current = selectedPreset() ?: return
        if (current.builtIn) return

        val answer = Messages.showYesNoDialog(
            project,
            "Delete preset \"${current.name}\"?",
            "Delete License Preset",
            Messages.getQuestionIcon(),
        )
        if (answer != Messages.YES) return

        service.deleteCustom(current.id)
        reloadPresets(BuiltInPresets.default.id)
    }

    private fun uniqueName(base: String): String {
        val existing = service.allPresets().map { it.name }.toMutableSet()
        if (base !in existing) return base

        var index = 2
        while ("$base ($index)" in existing) {
            index++
        }
        return "$base ($index)"
    }

    private fun updatePreview() {
        val style = styleResult?.style ?: if (projectMode) CommentStyle.block("/*", "*/") else null
        if (style == null) {
            previewArea.text = ""
            return
        }
        previewArea.text = HeaderRenderer.render(textArea.text, style, variables).trimEnd()
        previewArea.caretPosition = 0
    }

    private fun titledPanel(title: String, content: JComponent): JPanel {
        val panel = JPanel(BorderLayout(0, 4))
        panel.add(JBLabel(title), BorderLayout.NORTH)
        panel.add(content, BorderLayout.CENTER)
        return panel
    }
}
