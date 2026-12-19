package dev.homelet.licenseheader

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test

class HeaderRendererTest {

    private val variables = LicenseVariables(
        year = "2026",
        author = "Ada Lovelace",
        project = "Demo",
        file = "Main.kt",
    )

    @Test
    fun `renders C style block comments`() {
        val result = HeaderRenderer.render(
            "Copyright 2026 Ada",
            CommentStyle.block("/*", "*/"),
            variables,
        )

        assertEquals("/*\n * Copyright 2026 Ada\n */\n\n", result)
    }

    @Test
    fun `renders XML comments with indented body`() {
        val result = HeaderRenderer.render(
            "Copyright 2026 Ada",
            CommentStyle.block("<!--", "-->"),
            variables,
        )

        assertEquals("<!--\n  Copyright 2026 Ada\n-->\n\n", result)
    }

    @Test
    fun `renders line comments`() {
        val result = HeaderRenderer.render(
            "First line\n\nSecond line",
            CommentStyle.line("#"),
            variables,
        )

        assertEquals("# First line\n#\n# Second line\n\n", result)
    }

    @Test
    fun `renders plain text`() {
        val result = HeaderRenderer.render("First\nSecond", CommentStyle.plain, variables)

        assertEquals("First\nSecond\n\n", result)
    }

    @Test
    fun `expands placeholders`() {
        val text = "{{YEAR}} {{AUTHOR}} {{PROJECT}} {{FILE}}"

        assertEquals("2026 Ada Lovelace Demo Main.kt", HeaderRenderer.resolve(text, variables))
    }

    @Test
    fun `leaves unknown placeholders untouched`() {
        assertEquals("{{UNKNOWN}} 2026", HeaderRenderer.resolve("{{UNKNOWN}} {{YEAR}}", variables))
    }

    @Test
    fun `normalizes windows line endings`() {
        assertEquals("A\nB\n\n", HeaderRenderer.render("A\r\nB", CommentStyle.plain, variables))
    }
}
