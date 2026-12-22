package dev.homelet.dockerbuild

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Files
import java.nio.file.Path

class DockerProjectDetectorTest {

    @Test
    fun `missing and empty projects have no Dockerfiles`(@TempDir root: Path) {
        assertTrue(DockerProjectDetector.collectDockerfiles(null, emptySequence()).isEmpty())
        assertTrue(DockerProjectDetector.collectDockerfiles(root.resolve("missing"), emptySequence()).isEmpty())
        assertTrue(DockerProjectDetector.collectDockerfiles(root, emptySequence()).isEmpty())
    }

    @Test
    fun `root Dockerfile is detected even outside indexed modules`(@TempDir root: Path) {
        val file = Files.createFile(root.resolve("Dockerfile"))
        val files = DockerProjectDetector.collectDockerfiles(root, emptySequence())
        assertEquals(Dockerfile(file, root), files.single())
        assertEquals(DockerBuildContext(root), files.single().buildContext(true))
    }

    @Test
    fun `a single nested Dockerfile uses its own build directory`(@TempDir root: Path) {
        val directory = Files.createDirectories(root.resolve("services/my api/docker"))
        val file = Files.createFile(directory.resolve("Dockerfile"))
        val files = DockerProjectDetector.collectDockerfiles(root, sequenceOf(file))
        assertEquals(DockerBuildContext(directory), files.single().buildContext(false))
        assertEquals(DockerBuildContext(root, root.relativize(file)), files.single().buildContext(true))
        assertEquals(root.relativize(file).toString(), files.single().displayPath)
    }

    @Test
    fun `root comes first followed by unique paths in alphabetical order`(@TempDir root: Path) {
        val main = Files.createFile(root.resolve("Dockerfile"))
        val api = Files.createFile(Files.createDirectory(root.resolve("API")).resolve("Dockerfile"))
        val web = Files.createFile(Files.createDirectory(root.resolve("web")).resolve("Dockerfile"))
        val files = DockerProjectDetector.collectDockerfiles(root, sequenceOf(web, main, api, web))
        assertEquals(listOf(main, api, web), files.map { it.path })
        assertEquals(listOf(main, api, web).map { root.relativize(it).toString() }, files.map { it.displayPath })
    }

    @Test
    fun `directories variants and deleted files are ignored`(@TempDir root: Path) {
        val dir = Files.createDirectory(root.resolve("Dockerfile"))
        val other = Files.createFile(root.resolve("Dockerfile.dev"))
        val missing = dir.resolve("Dockerfile")
        val files = DockerProjectDetector.collectDockerfiles(root, sequenceOf(dir, other, missing))
        assertTrue(files.isEmpty())
    }

    @Test
    fun `an attached module outside the project directory shows its full path`(@TempDir root: Path) {
        val project = Files.createDirectory(root.resolve("project"))
        val file = Files.createFile(Files.createDirectory(root.resolve("module")).resolve("Dockerfile"))
        val files = DockerProjectDetector.collectDockerfiles(project, sequenceOf(file))
        assertEquals(file.toString(), files.single().displayPath)
        assertEquals(DockerBuildContext(project, Path.of("../module/Dockerfile")), files.single().buildContext(true))
    }
}
