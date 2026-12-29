package vip.mystery0.spw.xiaoling.host

/** 按尺寸和像素精确识别宿主图片；重复或未知资源绝不猜测。 */
class NativeIconCatalog(entries: List<Pair<Fingerprint, String>>) {
    class Fingerprint(val width: Int, val height: Int, pixels: IntArray) {
        private val pixels = pixels.clone()
        override fun equals(other: Any?): Boolean = other is Fingerprint && width == other.width &&
            height == other.height && pixels.contentEquals(other.pixels)
        override fun hashCode(): Int = 31 * (31 * width + height) + pixels.contentHashCode()
    }
    private val icons: Map<Fingerprint, String> = entries.toMap().also {
        require(it.size == entries.size) { "Ambiguous native icon resources" }
    }
    fun resolve(fingerprint: Fingerprint): String? = icons[fingerprint]
}
