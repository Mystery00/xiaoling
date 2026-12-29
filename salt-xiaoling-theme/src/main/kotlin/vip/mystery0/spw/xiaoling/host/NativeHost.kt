@file:OptIn(com.xuncorp.spw.workshop.api.UnstableSpwWorkshopApi::class)
package vip.mystery0.spw.xiaoling.host

import androidx.compose.runtime.Composer
import com.xuncorp.spw.workshop.api.WorkshopApi
import com.xuncorp.spw.workshop.api.SpwPlugin
import java.util.concurrent.CancellationException

/** 仅访问宿主实际提供的依赖。首先验证公开 API 所在归档，再尝试同进程的 Compose 运行时。 */
internal object NativeHost {
    fun discover(loader: ClassLoader): HostReflection {
        val seen = mutableSetOf<String>()
        var fallback: HostReflection? = null
        for (anchor in listOf(WorkshopApi::class.java, SpwPlugin::class.java, Composer::class.java,
            androidx.compose.ui.Modifier::class.java)) {
            val source = anchor.protectionDomain?.codeSource?.location?.toExternalForm() ?: continue
            if (!seen.add(source)) continue
            val index = optionalBinding { HostReflection(loader, anchor) } ?: continue
            if (index.containsAny("MainSurfaceContent", "SidebarRouteItem", "Voxzen:composeApp",
                    "LocalSaltConfigs", "miniPlayerCapsuleSurface")) return index
            if (fallback == null) fallback = index
        }
        // 元数据全部消失时，保留仍可独立验证的 Compose 绘制入口。
        return fallback ?: HostReflection(loader, emptyList())
    }
}

/** 兼容性失败只在当前能力边界处理，保留中断语义和虚拟机错误。 */
internal inline fun <T> optionalBinding(onError: (Throwable) -> Unit = {}, block: () -> T): T? {
    return try { block() }
    catch (failure: Throwable) {
        if (failure is InterruptedException || failure is CancellationException ||
            Thread.currentThread().isInterrupted) throw CancellationException("Discovery cancelled")
        if (failure !is Exception && failure !is LinkageError) throw failure
        onError(failure)
        null
    }
}
