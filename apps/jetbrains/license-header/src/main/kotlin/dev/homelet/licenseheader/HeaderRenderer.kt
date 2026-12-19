package dev.homelet.licenseheader

import com.intellij.openapi.project.Project
import com.intellij.openapi.vfs.VirtualFile
import java.time.Year

data class LicenseVariables(
    val year: String,
    val author: String,
    val project: String,
    val file: String,
)

object LicenseVariableFactory {
    fun forFile(project: Project, file: VirtualFile): LicenseVariables = LicenseVariables(
        year = Year.now().value.toString(),
        author = System.getProperty("user.name")?.takeIf { it.isNotBlank() } ?: "Your Name",
        project = project.name,
        file = file.name,
    )
}

object HeaderRenderer {

    private val placeholder = Regex("""\{\{(YEAR|AUTHOR|PROJECT|FILE)\}\}""")

    fun render(template: String, style: CommentStyle, variables: LicenseVariables): String {
        val resolved = resolve(template, variables)
            .replace("\r\n", "\n")
            .replace('\r', '\n')
            .trim()
        if (resolved.isEmpty()) return ""

        val lines = resolved.split('\n')
        val commented = when {
            style.isBlock -> renderBlock(lines, style)
            style.isLine -> renderLine(lines, style.linePrefix!!)
            else -> resolved
        }
        return commented.trimEnd() + "\n\n"
    }

    fun resolve(template: String, variables: LicenseVariables): String = placeholder.replace(template) { match ->
        when (match.groupValues[1]) {
            "YEAR" -> variables.year
            "AUTHOR" -> variables.author
            "PROJECT" -> variables.project
            "FILE" -> variables.file
            else -> match.value
        }
    }

    private fun renderBlock(lines: List<String>, style: CommentStyle): String = buildString {
        append(style.blockPrefix).append('\n')
        for (line in lines) {
            if (line.isEmpty()) {
                append(style.blockLinePrefix.trimEnd())
            } else {
                append(style.blockLinePrefix).append(line)
            }
            append('\n')
        }
        append(style.blockEndPrefix).append(style.blockSuffix)
    }

    private fun renderLine(lines: List<String>, prefix: String): String {
        val separator = if (prefix.endsWith(' ')) "" else " "
        return lines.joinToString("\n") { line ->
            if (line.isEmpty()) prefix.trimEnd() else prefix + separator + line
        }
    }
}
