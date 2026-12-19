package dev.homelet.licenseheader

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

class FallbackCommentStylesTest {

    @Test
    fun `java uses block comments`() {
        val style = FallbackCommentStyles.forName("Main.java")

        assertEquals("/*", style?.blockPrefix)
        assertEquals("*/", style?.blockSuffix)
    }

    @Test
    fun `python uses line comments`() {
        assertEquals("#", FallbackCommentStyles.forName("app.py")?.linePrefix)
    }

    @Test
    fun `xml uses html style block comments`() {
        val style = FallbackCommentStyles.forName("pom.xml")

        assertEquals("<!--", style?.blockPrefix)
        assertEquals("-->", style?.blockSuffix)
    }

    @Test
    fun `json has no comment support`() {
        assertNull(FallbackCommentStyles.forName("package.json"))
        assertTrue(FallbackCommentStyles.isNoCommentName("package.json"))
    }

    @Test
    fun `dotfiles use hash comments`() {
        assertEquals("#", FallbackCommentStyles.forName(".gitignore")?.linePrefix)
    }

    @Test
    fun `dockerfile variants use hash comments`() {
        assertEquals("#", FallbackCommentStyles.forName("Dockerfile.dev")?.linePrefix)
        assertEquals("#", FallbackCommentStyles.forName("Containerfile.web")?.linePrefix)
    }

    @Test
    fun `unknown extension is unknown`() {
        assertNull(FallbackCommentStyles.forName("file.unknown"))
        assertFalse(FallbackCommentStyles.isNoCommentName("file.unknown"))
    }

    @Test
    fun `preferred line comment list contains rust and go`() {
        assertTrue(FallbackCommentStyles.prefersLineComment("main.rs"))
        assertTrue(FallbackCommentStyles.prefersLineComment("main.go"))
    }
}
