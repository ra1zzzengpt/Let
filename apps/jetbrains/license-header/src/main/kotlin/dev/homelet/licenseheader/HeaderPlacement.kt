package dev.homelet.licenseheader

data class ReplacementRange(val start: Int, val end: Int)

/**
 * Finds where a header belongs. Scripts keep their shebang first, XML files keep the
 * declaration first, and HTML keeps the doctype first.
 */
object HeaderPlacement {

    fun insertionOffset(text: String): Int {
        val offset = if (text.startsWith('\uFEFF')) 1 else 0

        val lineEnd = text.indexOf('\n', offset)
        val lineEndIndex = if (lineEnd < 0) text.length else lineEnd
        val firstLine = text.substring(offset, lineEndIndex).trimEnd('\r')
        val afterFirstLine = if (lineEnd < 0) text.length else lineEnd + 1

        val trimmed = firstLine.trimStart()
        val leadingSpaces = firstLine.length - trimmed.length

        if (firstLine.startsWith("#!")) return afterFirstLine
        if (trimmed.startsWith("<?xml", ignoreCase = true)) return afterFirstLine
        if (trimmed.startsWith("<!DOCTYPE", ignoreCase = true)) return afterFirstLine

        if (trimmed.startsWith("<?php")) {
            // PHP code before the opening tag would be emitted as page text, so the
            // header must go after `<?php` even when code follows on the same line.
            val afterTag = offset + leadingSpaces + "<?php".length
            val restOfLine = text.substring(afterTag, lineEndIndex).trim()
            return if (restOfLine.isEmpty()) afterFirstLine else afterTag
        }

        return offset
    }
}

object TopComment {

    fun find(text: String, start: Int, style: CommentStyle): ReplacementRange? {
        if (style.isPlainText) return null

        var position = start
        while (position < text.length && (text[position].isWhitespace() || text[position] == '\uFEFF')) {
            position++
        }
        if (position >= text.length) return null

        return if (style.isBlock) {
            findBlock(text, position, style)
        } else {
            findLineComment(text, position, style.linePrefix!!)
        }
    }

    private fun findBlock(text: String, position: Int, style: CommentStyle): ReplacementRange? {
        val prefix = style.blockPrefix ?: return null
        val suffix = style.blockSuffix ?: return null
        if (!text.startsWith(prefix, position)) return null

        val suffixStart = text.indexOf(suffix, position + prefix.length)
        if (suffixStart < 0) return null

        val commentEnd = suffixStart + suffix.length
        return ReplacementRange(position, skipBlankLines(text, commentEnd))
    }

    private fun findLineComment(text: String, position: Int, prefix: String): ReplacementRange? {
        // Commenters often return "// " or "# " with a trailing space while real
        // comments may be written as "//" or "#", so compare without it.
        val marker = prefix.trimEnd()
        var end = position
        var found = false

        while (end < text.length) {
            val lineEnd = text.indexOf('\n', end).let { if (it < 0) text.length else it }
            val line = text.substring(end, lineEnd).trimStart()
            if (line.isEmpty()) break
            if (marker.isEmpty() || !line.startsWith(marker)) break

            found = true
            end = if (lineEnd < text.length) lineEnd + 1 else lineEnd
        }

        if (!found) return null
        return ReplacementRange(position, skipBlankLines(text, end))
    }

    /**
     * Removes the blank lines between the old comment and the following code while
     * keeping the indentation of that code line intact.
     */
    private fun skipBlankLines(text: String, from: Int): Int {
        var cursor = from
        var lastLineStart = from
        while (cursor < text.length && text[cursor].isWhitespace()) {
            if (text[cursor] == '\n') lastLineStart = cursor + 1
            cursor++
        }
        return if (cursor > from && cursor < text.length) lastLineStart else cursor
    }
}
