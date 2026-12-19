package dev.homelet.licenseheader

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test

class ProjectExtensionsTest {

    @Test
    fun `parses comma separated extensions`() {
        val result = ProjectHeaderApplicator.parseExtensions("kt, java, py")
        assertEquals(setOf("kt", "java", "py"), result)
    }

    @Test
    fun `normalizes dots wildcards and case`() {
        val result = ProjectHeaderApplicator.parseExtensions("*.KT; .java  TSX")
        assertEquals(setOf("kt", "java", "tsx"), result)
    }

    @Test
    fun `ignores empty entries`() {
        val result = ProjectHeaderApplicator.parseExtensions(" , , py,, ,")
        assertEquals(setOf("py"), result)
    }
}
