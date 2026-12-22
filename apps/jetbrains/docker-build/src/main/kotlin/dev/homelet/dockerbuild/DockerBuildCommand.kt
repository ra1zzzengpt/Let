package dev.homelet.dockerbuild

import java.nio.file.Path
import kotlin.io.path.invariantSeparatorsPathString

/**
 * Builds the shell command executed in the integrated terminal.
 *
 * The optional -f path is relative to the terminal working directory.
 * Sudo can be disabled to run plain `docker ...`.
 * Push is chained with `&&`, so the image is pushed only when the build succeeds.
 */
object DockerBuildCommand {
    const val DEFAULT_TAG_SUFFIX = ":latest"

    private val SIMPLE_PATH = Regex("[a-zA-Z0-9._/-]+")
    private val TAG_PATTERN = Regex("[A-Za-z0-9][A-Za-z0-9._:/@-]*")

    fun buildCommand(
        tag: String? = null,
        push: Boolean = false,
        useSudo: Boolean = true,
        dockerfile: Path? = null,
    ): String {
        val docker = if (useSudo) "sudo docker" else "docker"
        val normalizedTag = tag?.trim().orEmpty()
        val build = buildString {
            append("$docker build")
            if (dockerfile != null) append(" -f ${shellPath(dockerfile)}")
            if (normalizedTag.isNotEmpty()) append(" -t $normalizedTag")
            append(" .")
        }

        return if (push && normalizedTag.isNotEmpty()) {
            "$build && $docker push $normalizedTag"
        } else {
            build
        }
    }

    private fun shellPath(path: Path): String {
        val text = path.invariantSeparatorsPathString
        require(text.none { it.isISOControl() }) { "Dockerfile path contains control characters" }
        if (SIMPLE_PATH.matches(text)) return text
        // The terminal receives a command line, not an argv array. Quote paths as one shell word.
        return "'" + text.replace("'", "'\\''") + "'"
    }

    fun isValidTag(tag: String): Boolean {
        val trimmed = tag.trim()
        return trimmed.isNotEmpty() &&
            trimmed.length <= 255 &&
            TAG_PATTERN.matches(trimmed)
    }

    /**
     * Suggests a tag based on the project name, e.g. `my-project:latest`.
     */
    fun suggestTag(projectName: String?): String {
        val base = projectName
            ?.trim()
            ?.lowercase()
            ?.replace(Regex("[^a-z0-9._-]+"), "-")
            ?.trim('-')
            ?.takeIf { it.isNotEmpty() }
            ?: "image"
        return base + DEFAULT_TAG_SUFFIX
    }
}
