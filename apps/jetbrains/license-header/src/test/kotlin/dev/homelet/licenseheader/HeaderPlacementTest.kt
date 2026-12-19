package dev.homelet.licenseheader

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Test

class HeaderPlacementTest {

    @Test
    fun `normal file starts at zero`() {
        assertEquals(0, HeaderPlacement.insertionOffset("package demo\n"))
    }

    @Test
    fun `BOM stays before the header`() {
        assertEquals(1, HeaderPlacement.insertionOffset("\uFEFFpackage demo\n"))
    }

    @Test
    fun `shebang stays first`() {
        val text = "#!/usr/bin/env python3\nprint('hello')\n"
        assertEquals(text.indexOf('\n') + 1, HeaderPlacement.insertionOffset(text))
    }

    @Test
    fun `shebang without a newline`() {
        val text = "#!/bin/sh"
        assertEquals(text.length, HeaderPlacement.insertionOffset(text))
    }

    @Test
    fun `xml declaration stays first`() {
        val text = "<?xml version=\"1.0\"?>\n<root/>\n"
        assertEquals(text.indexOf('\n') + 1, HeaderPlacement.insertionOffset(text))
    }

    @Test
    fun `html doctype stays first`() {
        val text = "<!DOCTYPE html>\n<html></html>\n"
        assertEquals(text.indexOf('\n') + 1, HeaderPlacement.insertionOffset(text))
    }

    @Test
    fun `php opening tag on its own line stays first`() {
        val text = "<?php\n\necho 'hello';\n"
        assertEquals(text.indexOf('\n') + 1, HeaderPlacement.insertionOffset(text))
    }

    @Test
    fun `php opening tag with inline code keeps the header inside php`() {
        assertEquals("<?php".length, HeaderPlacement.insertionOffset("<?php echo 'hello';\n"))
    }

    @Test
    fun `php declare statement keeps the header inside php`() {
        val text = "<?php declare(strict_types=1);\n\necho 'hello';\n"
        assertEquals("<?php".length, HeaderPlacement.insertionOffset(text))
    }

    @Test
    fun `block comment is found and includes trailing whitespace`() {
        val text = "/* old */\n\ncode"
        val range = TopComment.find(text, 0, CommentStyle.block("/*", "*/"))

        assertEquals(ReplacementRange(0, text.indexOf("code")), range)
    }

    @Test
    fun `replacing a comment keeps code indentation`() {
        val text = "/* old */\n\n    code"
        val range = TopComment.find(text, 0, CommentStyle.block("/*", "*/"))

        assertEquals(ReplacementRange(0, text.indexOf("    code")), range)
    }

    @Test
    fun `line comment is found`() {
        val text = "# old\n# more\n\ncode"
        val range = TopComment.find(text, 0, CommentStyle.line("#"))

        assertEquals(ReplacementRange(0, text.indexOf("code")), range)
    }

    @Test
    fun `line comment prefix with space matches unpadded lines`() {
        val text = "#old\ncode"
        val range = TopComment.find(text, 0, CommentStyle.line("# "))

        assertEquals(ReplacementRange(0, text.indexOf("code")), range)
    }

    @Test
    fun `line comment after shebang is found`() {
        val text = "#!/bin/sh\n# old\ncode"
        val start = HeaderPlacement.insertionOffset(text)
        val range = TopComment.find(text, start, CommentStyle.line("#"))

        assertEquals(ReplacementRange(start, text.indexOf("code")), range)
    }

    @Test
    fun `no leading comment returns null`() {
        assertNull(TopComment.find("package demo", 0, CommentStyle.block("/*", "*/")))
    }

    @Test
    fun `plain text never replaces a comment`() {
        assertNull(TopComment.find("# old\ncode", 0, CommentStyle.plain))
    }
}
