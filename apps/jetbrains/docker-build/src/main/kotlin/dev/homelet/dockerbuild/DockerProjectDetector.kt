package dev.homelet.dockerbuild

import com.intellij.openapi.project.Project
import com.intellij.openapi.project.guessProjectDir
import com.intellij.psi.search.FilenameIndex
import com.intellij.psi.search.GlobalSearchScope
import java.nio.file.Files
import java.nio.file.Path

internal data class DockerBuildContext(val directory: Path, val dockerfile: Path? = null)

internal data class Dockerfile(val path: Path, val projectRoot: Path?) {
    val displayPath: String = if (projectRoot != null && path.startsWith(projectRoot)) {
        projectRoot.relativize(path).toString()
    } else {
        path.toString()
    }

    fun buildContext(fromProjectRoot: Boolean): DockerBuildContext {
        if (!fromProjectRoot || projectRoot == null || projectRoot == path.parent) {
            return DockerBuildContext(path.parent)
        }
        // An attached module may be on another drive, where no relative path exists.
        val file = if (projectRoot.root == path.root) projectRoot.relativize(path) else path
        return DockerBuildContext(projectRoot, file)
    }
}

internal object DockerProjectDetector {
    const val DOCKERFILE_NAME = "Dockerfile"

    private fun projectRoot(project: Project): Path? = project.guessProjectDir()
        ?.takeIf { it.isInLocalFileSystem }
        ?.toNioPath()
        ?: project.basePath?.let { Path.of(it) }

    // Keep the index lookup lazy: a root Dockerfile already enables the toolbar action.
    private fun indexedFiles(project: Project): Sequence<Path> = sequence {
        val scope = GlobalSearchScope.projectScope(project)
        for (file in FilenameIndex.getVirtualFilesByName(DOCKERFILE_NAME, scope)) {
            if (file.isValid && file.isInLocalFileSystem && !file.isDirectory) {
                yield(file.toNioPath())
            }
        }
    }

    fun hasDockerfile(project: Project): Boolean =
        candidates(projectRoot(project), indexedFiles(project)).any()

    fun findDockerfiles(project: Project): List<Dockerfile> {
        val root = projectRoot(project)
        return collectDockerfiles(root, indexedFiles(project))
    }

    // The project directory itself need not belong to an indexed module.
    private fun candidates(root: Path?, indexed: Sequence<Path>): Sequence<Path> =
        (sequenceOf(root?.resolve(DOCKERFILE_NAME)).filterNotNull() + indexed)
            .distinct()
            .filter { it.fileName.toString() == DOCKERFILE_NAME && Files.isRegularFile(it) }

    internal fun collectDockerfiles(root: Path?, indexed: Sequence<Path>): List<Dockerfile> =
        candidates(root, indexed)
            .map { Dockerfile(it, root) }
            .sortedWith(compareBy({ it.path.parent != root }, { it.displayPath }))
            .toList()
}
