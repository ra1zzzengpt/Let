package dev.homelet.licenseheader

import com.intellij.lang.Commenter
import com.intellij.lang.LanguageCommenters
import com.intellij.openapi.application.ReadAction
import com.intellij.openapi.project.Project
import com.intellij.openapi.vfs.VirtualFile
import com.intellij.psi.PsiManager

/**
 * How a header is wrapped for a particular file. At least one of [blockPrefix] or
 * [linePrefix] is normally set; a style with neither is inserted as plain text.
 */
data class CommentStyle(
    val blockPrefix: String? = null,
    val blockSuffix: String? = null,
    val linePrefix: String? = null,
    val blockLinePrefix: String = " * ",
    val blockEndPrefix: String = " ",
) {
    val isBlock: Boolean get() = blockPrefix != null && blockSuffix != null
    val isLine: Boolean get() = linePrefix != null
    val isPlainText: Boolean get() = !isBlock && !isLine

    val label: String
        get() = when {
            isBlock -> "block $blockPrefix ... $blockSuffix"
            isLine -> "line $linePrefix"
            else -> "plain text (no comment markers)"
        }

    companion object {
        fun block(prefix: String, suffix: String): CommentStyle {
            val indented = prefix == "<!--" || prefix == "{-" || prefix == "(*"
            return CommentStyle(
                blockPrefix = prefix,
                blockSuffix = suffix,
                blockLinePrefix = if (indented) "  " else " * ",
                blockEndPrefix = if (suffix == "*/") " " else "",
            )
        }

        fun line(prefix: String): CommentStyle = CommentStyle(linePrefix = prefix)

        val plain: CommentStyle = CommentStyle()
    }
}

data class CommentStyleResult(
    val style: CommentStyle?,
    val warning: String? = null,
) {
    val canApply: Boolean get() = style != null
}

/** Preview and insertion must agree, so detection lives in one place. */
object CommentStyles {

    fun detect(project: Project?, file: VirtualFile): CommentStyleResult =
        ReadAction.compute<CommentStyleResult, RuntimeException> { detectInReadAction(project, file) }

    private fun detectInReadAction(project: Project?, file: VirtualFile): CommentStyleResult {
        if (FallbackCommentStyles.isNoCommentName(file.name)) {
            return CommentStyleResult(
                style = null,
                warning = "This file type does not support comments. Choose a source file or a different format.",
            )
        }

        if (FallbackCommentStyles.prefersFallbackStyle(file.name)) {
            val fallback = FallbackCommentStyles.forName(file.name)
            if (fallback != null) {
                return CommentStyleResult(fallback)
            }
        }

        val commenter = commenterFor(project, file)
        val detected = commenter?.let(::fromCommenter)
        if (detected != null) {
            if (FallbackCommentStyles.prefersLineComment(file.name) && detected.linePrefix != null) {
                return CommentStyleResult(CommentStyle.line(detected.linePrefix))
            }
            return CommentStyleResult(detected)
        }

        val fallback = FallbackCommentStyles.forName(file.name)
        if (fallback != null) {
            val warning = if (fallback.isPlainText) {
                "No comment syntax is known for this file type; the header will be inserted as plain text."
            } else {
                null
            }
            return CommentStyleResult(fallback, warning)
        }

        return CommentStyleResult(
            style = CommentStyle.plain,
            warning = "Comment syntax is unknown for this file type; the header will be inserted as plain text.",
        )
    }

    private fun commenterFor(project: Project?, file: VirtualFile): Commenter? {
        if (project == null || project.isDisposed || !file.isValid) return null
        val psiFile = PsiManager.getInstance(project).findFile(file) ?: return null
        return LanguageCommenters.INSTANCE.forLanguage(psiFile.language)
    }

    private fun fromCommenter(commenter: Commenter): CommentStyle? {
        val blockPrefix = commenter.blockCommentPrefix?.takeIf { it.isNotEmpty() }
        val blockSuffix = commenter.blockCommentSuffix?.takeIf { it.isNotEmpty() }
        if (blockPrefix != null && blockSuffix != null) {
            return CommentStyle.block(blockPrefix, blockSuffix)
        }
        val linePrefix = commenter.lineCommentPrefix?.takeIf { it.isNotEmpty() }
        if (linePrefix != null) {
            return CommentStyle.line(linePrefix)
        }
        return null
    }
}

/**
 * Last-resort mapping by file name for cases where no language/commenter is available
 * (for example a file type whose plugin is not installed).
 */
object FallbackCommentStyles {

    private val lineComments = mapOf(
        "ada" to "--", "adb" to "--", "ads" to "--",
        "asm" to ";", "s" to ";",
        "bash" to "#", "zsh" to "#", "fish" to "#", "ksh" to "#", "sh" to "#",
        "bat" to "REM", "cmd" to "REM",
        "clj" to ";", "cljs" to ";", "cljc" to ";", "edn" to ";",
        "cl" to ";", "el" to ";", "lisp" to ";", "scm" to ";", "ss" to ";", "rkt" to ";",
        "cmake" to "#", "conf" to "#", "cfg" to "#", "ini" to ";", "properties" to "#",
        "dart" to "//", "groovy" to "//", "gradle" to "//", "go" to "//", "proto" to "//",
        "rs" to "//", "swift" to "//", "pas" to "//",
        "elm" to "--", "hs" to "--", "lhs" to "--", "lua" to "--", "sql" to "--",
        "erl" to "%", "hrl" to "%", "tex" to "%", "sty" to "%", "cls" to "%",
        "ex" to "#", "exs" to "#", "jl" to "#", "mk" to "#", "nix" to "#",
        "pl" to "#", "pm" to "#", "py" to "#", "pyw" to "#", "r" to "#", "rb" to "#",
        "ps1" to "#", "psm1" to "#", "tf" to "#", "tfvars" to "#", "hcl" to "#",
        "toml" to "#", "yaml" to "#", "yml" to "#",
        "f" to "!", "f90" to "!", "f95" to "!", "for" to "!",
        "vb" to "'", "vbs" to "'", "vim" to "\"",
        "gitignore" to "#", "gitattributes" to "#", "editorconfig" to "#",
        "dockerignore" to "#", "npmrc" to "#", "yarnrc" to "#",
        "prettierignore" to "#", "eslintignore" to "#", "htaccess" to "#",
        "ignore" to "#", "env" to "#",
    )

    private val blockComments = mapOf(
        "c" to ("/*" to "*/"), "h" to ("/*" to "*/"),
        "cc" to ("/*" to "*/"), "cpp" to ("/*" to "*/"), "cxx" to ("/*" to "*/"),
        "hh" to ("/*" to "*/"), "hpp" to ("/*" to "*/"), "hxx" to ("/*" to "*/"),
        "m" to ("/*" to "*/"), "mm" to ("/*" to "*/"),
        "cs" to ("/*" to "*/"), "java" to ("/*" to "*/"), "kt" to ("/*" to "*/"),
        "kts" to ("/*" to "*/"), "scala" to ("/*" to "*/"), "php" to ("/*" to "*/"),
        "js" to ("/*" to "*/"), "jsx" to ("/*" to "*/"), "mjs" to ("/*" to "*/"),
        "cjs" to ("/*" to "*/"), "ts" to ("/*" to "*/"), "tsx" to ("/*" to "*/"),
        "css" to ("/*" to "*/"), "scss" to ("/*" to "*/"), "sass" to ("/*" to "*/"),
        "less" to ("/*" to "*/"), "sql" to ("/*" to "*/"),
        "html" to ("<!--" to "-->"), "htm" to ("<!--" to "-->"), "xhtml" to ("<!--" to "-->"),
        "xml" to ("<!--" to "-->"), "xsd" to ("<!--" to "-->"), "xsl" to ("<!--" to "-->"),
        "xslt" to ("<!--" to "-->"), "svg" to ("<!--" to "-->"), "vue" to ("<!--" to "-->"),
        "svelte" to ("<!--" to "-->"), "astro" to ("<!--" to "-->"),
        "md" to ("<!--" to "-->"), "markdown" to ("<!--" to "-->"), "mdx" to ("<!--" to "-->"),
    )

    private val specialNames = mapOf(
        "makefile" to CommentStyle.line("#"),
        "gnumakefile" to CommentStyle.line("#"),
        "dockerfile" to CommentStyle.line("#"),
        "containerfile" to CommentStyle.line("#"),
        "jenkinsfile" to CommentStyle.line("//"),
        "vagrantfile" to CommentStyle.line("#"),
        "gemfile" to CommentStyle.line("#"),
        "rakefile" to CommentStyle.line("#"),
        "podfile" to CommentStyle.line("#"),
        "brewfile" to CommentStyle.line("#"),
        "justfile" to CommentStyle.line("#"),
        "caddyfile" to CommentStyle.line("#"),
        "tiltfile" to CommentStyle.line("#"),
        "procfile" to CommentStyle.line("#"),
        "cmakelists.txt" to CommentStyle.line("#"),
    )

    private val noCommentExtensions = setOf(
        "json", "jsonl", "ndjson", "geojson", "ipynb", "webmanifest", "har", "map",
        "csv", "tsv",
    )

    private val plainExtensions = setOf("txt", "text", "log")

    private val linePreferredExtensions = setOf(
        "sql", "rs", "go", "swift", "dart", "proto", "gradle", "groovy",
    )

    private val fallbackPreferredExtensions = setOf(
        "md", "markdown", "mdx", "vue", "svelte", "astro",
    )

    fun forName(name: String): CommentStyle? {
        val lower = name.lowercase()
        specialNames[lower]?.let { return it }

        if (lower.startsWith(".env")) return CommentStyle.line("#")
        if (lower.startsWith("dockerfile") || lower.startsWith("containerfile")) {
            return CommentStyle.line("#")
        }
        if (lower.startsWith("makefile") || lower.startsWith("cmakelists")) {
            return CommentStyle.line("#")
        }

        val extension = lower.substringAfterLast('.', "")
        if (extension.isEmpty()) return null
        if (extension in noCommentExtensions) return null
        if (extension in plainExtensions) return CommentStyle.plain

        lineComments[extension]?.let { return CommentStyle.line(it) }
        blockComments[extension]?.let { (prefix, suffix) -> return CommentStyle.block(prefix, suffix) }
        return null
    }

    fun isNoCommentName(name: String): Boolean {
        val extension = name.lowercase().substringAfterLast('.', "")
        return extension in noCommentExtensions
    }

    fun prefersLineComment(name: String): Boolean {
        val extension = name.lowercase().substringAfterLast('.', "")
        return extension in linePreferredExtensions
    }

    fun prefersFallbackStyle(name: String): Boolean {
        val extension = name.lowercase().substringAfterLast('.', "")
        return extension in fallbackPreferredExtensions
    }
}
