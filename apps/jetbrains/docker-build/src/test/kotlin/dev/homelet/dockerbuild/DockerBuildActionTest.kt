package dev.homelet.dockerbuild

import com.intellij.openapi.actionSystem.ActionUpdateThread
import com.intellij.openapi.actionSystem.Presentation
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

class DockerBuildActionTest {

    @Test
    fun `action update runs on background thread`() {
        assertEquals(ActionUpdateThread.BGT, DockerBuildAction().actionUpdateThread)
    }

    @Test
    fun `action is hidden and disabled when no project is open`() {
        val presentation = Presentation()

        DockerBuildAction.applyPresentation(presentation, hasProject = false, hasDockerfile = false)

        assertFalse(presentation.isVisible)
        assertFalse(presentation.isEnabled)
        assertEquals(
            "Requires a Dockerfile in the project root",
            presentation.description,
        )
    }

    @Test
    fun `action is visible but disabled when project has no root Dockerfile`() {
        val presentation = Presentation()

        DockerBuildAction.applyPresentation(presentation, hasProject = true, hasDockerfile = false)

        assertTrue(presentation.isVisible)
        assertFalse(presentation.isEnabled)
        assertEquals(
            "Requires a Dockerfile in the project root",
            presentation.description,
        )
    }

    @Test
    fun `action is visible and enabled when project has root Dockerfile`() {
        val presentation = Presentation()

        DockerBuildAction.applyPresentation(presentation, hasProject = true, hasDockerfile = true)

        assertTrue(presentation.isVisible)
        assertTrue(presentation.isEnabled)
        assertEquals(
            "Build the project image with an optional tag, sudo toggle, and push it after a successful build",
            presentation.description,
        )
    }
}
