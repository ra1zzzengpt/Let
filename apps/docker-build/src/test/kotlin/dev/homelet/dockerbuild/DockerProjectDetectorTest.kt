package dev.homelet.dockerbuild

import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Files
import java.nio.file.Path

class DockerProjectDetectorTest {

    @Test
    fun `null or missing directory has no Dockerfile`(@TempDir tempDir: Path) {
        assertFalse(DockerProjectDetector.hasDockerfile(null))
        assertFalse(DockerProjectDetector.hasDockerfile(tempDir.resolve("missing")))
    }

    @Test
    fun `empty project root has no Dockerfile`(@TempDir tempDir: Path) {
        assertFalse(DockerProjectDetector.hasDockerfile(tempDir))
    }

    @Test
    fun `regular Dockerfile in project root is detected`(@TempDir tempDir: Path) {
        Files.writeString(tempDir.resolve("Dockerfile"), "FROM alpine:latest\n")
        assertTrue(DockerProjectDetector.hasDockerfile(tempDir))
    }

    @Test
    fun `Dockerfile in subdirectory does not activate root check`(@TempDir tempDir: Path) {
        val nested = Files.createDirectories(tempDir.resolve("docker"))
        Files.writeString(nested.resolve("Dockerfile"), "FROM alpine:latest\n")
        assertFalse(DockerProjectDetector.hasDockerfile(tempDir))
    }

    @Test
    fun `directory named Dockerfile is ignored`(@TempDir tempDir: Path) {
        Files.createDirectory(tempDir.resolve("Dockerfile"))
        assertFalse(DockerProjectDetector.hasDockerfile(tempDir))
    }

    @Test
    fun `other filenames like Dockerfile dev are ignored`(@TempDir tempDir: Path) {
        Files.writeString(tempDir.resolve("Dockerfile.dev"), "FROM alpine:latest\n")
        assertFalse(DockerProjectDetector.hasDockerfile(tempDir))
    }

    @Test
    fun `null project resolves no root`() {
        assertNull(DockerProjectDetector.findProjectRoot(null))
        assertNull(DockerProjectDetector.findDockerfileRoot(null))
    }
}
