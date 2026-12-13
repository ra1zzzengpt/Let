package dev.homelet.dockerbuild

import com.intellij.openapi.project.Project
import com.intellij.openapi.project.guessProjectDir
import java.nio.file.Files
import java.nio.file.Path

/**
 * Resolves the local project root directory and checks for a root `Dockerfile`.
 */
object DockerProjectDetector {
    const val DOCKERFILE_NAME = "Dockerfile"

    fun hasDockerfile(rootDir: Path?): Boolean {
        return rootDir != null && Files.isRegularFile(rootDir.resolve(DOCKERFILE_NAME))
    }

    fun findProjectRoot(project: Project?): Path? {
        if (project == null || project.isDefault || project.isDisposed) {
            return null
        }

        val guessed = project.guessProjectDir()
            ?.takeIf { it.isInLocalFileSystem }
            ?.toNioPath()
        if (guessed != null) {
            return guessed
        }

        return project.basePath?.let { Path.of(it) }
    }

    fun findDockerfileRoot(project: Project?): Path? {
        return findProjectRoot(project)?.takeIf(::hasDockerfile)
    }
}
