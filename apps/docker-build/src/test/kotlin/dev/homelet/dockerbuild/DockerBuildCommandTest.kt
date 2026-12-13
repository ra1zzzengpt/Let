package dev.homelet.dockerbuild

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

class DockerBuildCommandTest {

    @Test
    fun `build without a tag stays the plain command`() {
        assertEquals("sudo docker build .", DockerBuildCommand.buildCommand())
        assertEquals("sudo docker build .", DockerBuildCommand.buildCommand(tag = null))
        assertEquals("sudo docker build .", DockerBuildCommand.buildCommand(tag = "  "))
    }

    @Test
    fun `tag is added as the image name`() {
        assertEquals(
            "sudo docker build -t my-app:1.0 .",
            DockerBuildCommand.buildCommand(tag = "my-app:1.0"),
        )
        assertEquals(
            "sudo docker build -t my-app:1.0 .",
            DockerBuildCommand.buildCommand(tag = "  my-app:1.0  "),
        )
    }

    @Test
    fun `push is chained only when build succeeds`() {
        assertEquals(
            "sudo docker build -t registry.example.com/team/app:2 . && sudo docker push registry.example.com/team/app:2",
            DockerBuildCommand.buildCommand(tag = "registry.example.com/team/app:2", push = true),
        )
    }

    @Test
    fun `push without a tag is ignored`() {
        assertEquals(
            "sudo docker build .",
            DockerBuildCommand.buildCommand(tag = null, push = true),
        )
    }

    @Test
    fun `sudo can be disabled`() {
        assertEquals(
            "docker build .",
            DockerBuildCommand.buildCommand(useSudo = false),
        )
        assertEquals(
            "docker build -t my-app:latest .",
            DockerBuildCommand.buildCommand(tag = "my-app:latest", useSudo = false),
        )
        assertEquals(
            "docker build -t my-app:latest . && docker push my-app:latest",
            DockerBuildCommand.buildCommand(tag = "my-app:latest", push = true, useSudo = false),
        )
    }

    @Test
    fun `valid tags are accepted`() {
        assertTrue(DockerBuildCommand.isValidTag("my-app:latest"))
        assertTrue(DockerBuildCommand.isValidTag("registry.example.com:5000/team/app:1.2.3"))
        assertTrue(DockerBuildCommand.isValidTag("app"))
    }

    @Test
    fun `invalid tags are rejected`() {
        assertFalse(DockerBuildCommand.isValidTag(""))
        assertFalse(DockerBuildCommand.isValidTag("   "))
        assertFalse(DockerBuildCommand.isValidTag("my app:latest"))
        assertFalse(DockerBuildCommand.isValidTag("app; rm -rf /"))
        assertFalse(DockerBuildCommand.isValidTag("-app:latest"))
        assertFalse(DockerBuildCommand.isValidTag("app:lat\nest"))
    }

    @Test
    fun `suggested tag is derived from the project name`() {
        assertEquals("my-project:latest", DockerBuildCommand.suggestTag("My Project"))
        assertEquals("image:latest", DockerBuildCommand.suggestTag(null))
        assertEquals("image:latest", DockerBuildCommand.suggestTag("  "))
    }
}
