package dev.homelet.dockerbuild

/**
 * Builds the shell command executed in the integrated terminal.
 *
 * A tag is optional: without it the command stays `sudo docker build .`.
 * Sudo can be disabled to run plain `docker ...`.
 * Push is chained with `&&`, so the image is pushed only when the build succeeds.
 */
object DockerBuildCommand {
    const val DEFAULT_TAG_SUFFIX = ":latest"

    private val TAG_PATTERN = Regex("[A-Za-z0-9][A-Za-z0-9._:/@-]*")

    fun buildCommand(
        tag: String? = null,
        push: Boolean = false,
        useSudo: Boolean = true,
    ): String {
        val docker = if (useSudo) "sudo docker" else "docker"
        val normalizedTag = tag?.trim().orEmpty()
        val build = if (normalizedTag.isEmpty()) {
            "$docker build ."
        } else {
            "$docker build -t $normalizedTag ."
        }

        return if (push && normalizedTag.isNotEmpty()) {
            "$build && $docker push $normalizedTag"
        } else {
            build
        }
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
