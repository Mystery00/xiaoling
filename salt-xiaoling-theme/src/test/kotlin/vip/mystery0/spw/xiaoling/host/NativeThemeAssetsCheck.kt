package vip.mystery0.spw.xiaoling.host

object NativeThemeAssetsCheck {
    @JvmStatic fun main(args: Array<String>) {
        val first = NativeIconCatalog.Fingerprint(2, 1, intArrayOf(1, 2))
        val second = NativeIconCatalog.Fingerprint(2, 1, intArrayOf(2, 1))
        val catalog = NativeIconCatalog(listOf(first to "songs", second to "albums"))
        check(catalog.resolve(NativeIconCatalog.Fingerprint(2, 1, intArrayOf(1, 2))) == "songs")
        check(catalog.resolve(NativeIconCatalog.Fingerprint(2, 1, intArrayOf(2, 1))) == "albums")
        check(catalog.resolve(NativeIconCatalog.Fingerprint(1, 2, intArrayOf(1, 2))) == null)
        check(runCatching { NativeIconCatalog(listOf(first to "songs", first to "albums")) }.isFailure)
        println("PASS: native icon matching rejects unknown and ambiguous resources")
    }
}
