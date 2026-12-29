package vip.mystery0.spw.xiaoling.host

import java.net.URLClassLoader
import java.nio.file.Files
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/** 只改写测试夹具的等长 JVM 符号。保留 Kotlin 声明描述符，不接触用户安装的任何文件。 */
object CompatibilityCheck {
    private fun rename(type: Class<*>, renames: Map<String, String>): ByteArray {
        val name = type.name.replace('.', '/') + ".class"
        val bytes = checkNotNull(type.classLoader.getResourceAsStream(name)).use { it.readBytes() }
        renames.forEach { (from, to) ->
            require(from.length == to.length)
            val old = from.toByteArray()
            var edits = 0
            for (pos in 3..bytes.size - old.size) {
                // 对应 CONSTANT_Utf8 的完整类名或成员。嵌在元数据中的原始类描述符不变。
                if (bytes[pos - 3].toInt() != 1 || bytes[pos - 2].toInt() != 0 ||
                    bytes[pos - 1].toInt() and 255 != old.size ||
                    !old.indices.all { i -> bytes[pos + i] == old[i] }) continue
                to.toByteArray().copyInto(bytes, pos)
                edits++
            }
            check(edits == 1) { "Unexpected fixture symbol count: $from" }
        }
        return bytes
    }

    private fun shuffled(suffix: Char) {
        val type = DynamicFixture::class.java
        val before = type.name.replace('.', '/')
        val after = before.dropLast(1) + suffix
        val bytes = rename(type, mapOf(before to after, "getLight" to "zzLight$suffix", "getDark" to "zzDark$suffix"))
        val original = PaletteFixture::class.java
        val palette = original.name.replace('.', '/')
        val alias = palette.dropLast(1) + suffix
        val colorBytes = rename(original, mapOf(palette to alias, "highlightState" to "changedField0$suffix",
            "getHighlight" to "getShuffled$suffix"))
        val file = Files.createTempFile("xiaoling-fixture-", ".jar")
        try {
            ZipOutputStream(Files.newOutputStream(file)).use { zip ->
                for ((key, value) in listOf(after to bytes, alias to colorBytes)) {
                    zip.putNextEntry(ZipEntry("$key.class"))
                    zip.write(value)
                    zip.closeEntry()
                }
            }
            URLClassLoader(arrayOf(file.toUri().toURL()), type.classLoader).use { loader ->
                val host = HostReflection(loader, listOf(file))
                // 两个样例分开验证，动态色板仍然指向原始颜色类型。
                val dynamic = host.type(type.name)
                check(dynamic.name == after.replace('/', '.'))
                val names = host.constructorParameterNames(dynamic, 2)
                val binding = NativePaletteBinding.resolve(original, dynamic, NativePaletteBinding.COLOR_NAMES, names)
                check(binding.lightGetter.name == "zzLight$suffix" && binding.darkGetter.name == "zzDark$suffix")
                val moved = host.type(original.name)
                check(moved.name == alias.replace('/', '.'))
                val sample = moved.declaredConstructors.single().newInstance(*Array<Any>(11) { 101L + it })
                check(moved.getDeclaredMethod("getShuffled$suffix").invoke(sample) == 101L)
                check(moved.getDeclaredField("changedField0$suffix").type.name.contains("MutableState"))
                check(host.constructorParameterNames(moved, 11) == NativePaletteBinding.COLOR_NAMES)
            }
        } finally { Files.deleteIfExists(file) }
    }

    @JvmStatic fun main(args: Array<String>) {
        shuffled('X')
        shuffled('Y')
        val report = HookHealth()
        report.matched(Part.CAPTION)
        report.matched(Part.CONTROLS, 2)
        report.installed(Part.CONTROLS)
        report.matched(Part.ICONS)
        report.installed(Part.ICONS)
        report.attempt(Part.CAPTION, "窗口按钮不兼容") { throw NoSuchMethodError("test") }
        report.hit(Part.CAPTION)
        check(!report.registered(Part.CAPTION))
        report.finish()
        fun row(part: Part) = report.rows().single { it.part == part }
        check(row(Part.CAPTION).state == HookHealth.State.SKIPPED)
        check(row(Part.ICONS).state == HookHealth.State.READY)
        report.hit(Part.ICONS)
        report.hit(Part.CONTROLS)
        check(row(Part.CONTROLS).state == HookHealth.State.LIMITED)
        check(row(Part.ICONS).state == HookHealth.State.ACTIVE)
        report.stop()
        report.hit(Part.CAPTION)
        check(!row(Part.CAPTION).hit)
        check(runCatching { optionalBinding { throw java.util.concurrent.CancellationException() } }.isFailure)
        println("PASS: two renamed Kotlin fixtures, linkage fallback, partial registration, live hits and session isolation")
    }
}
