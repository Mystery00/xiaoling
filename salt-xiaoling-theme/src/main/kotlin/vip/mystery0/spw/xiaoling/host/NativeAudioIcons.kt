package vip.mystery0.spw.xiaoling.host

import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.remember
import kotlinx.coroutines.flow.StateFlow
import java.lang.invoke.MethodType
import java.lang.reflect.Field
import java.lang.reflect.Method
import java.lang.reflect.Modifier

/** 只读取 SPW 已在用的音量和输出状态。服务、音频设备、系统音量均由宿主管理。 */
internal class NativeAudioIcons private constructor(
    private val volume: Getter?,
    private val output: Output?
) {
    val volumeAvailable: Boolean get() = volume != null
    val outputAvailable: Boolean get() = output != null

    private data class Getter(private val owner: Field, private val method: Method) {
        fun read(): Any? = method.invoke(owner.get(null))
    }

    private class Output(val selected: Getter, val devices: Getter, val id: Method,
                         val name: Method, val deviceName: Method)

    // AppConfig.getVolume 读取原生 MutableFloatState。未能确认音量时交还原画笔。
    fun volumeCell(): Int {
        val value = optional { volume?.read() as? Float } ?: return -1
        return NativeTransport.volumeCell(value)
    }

    @Composable
    fun currentOutputCell(): Int {
        val binding = output ?: return ENGINE
        val selected = optional { binding.selected.read() as? String } ?: return ENGINE
        if (selected.isBlank() || selected == "follow_system") return ENGINE
        // 与原生音频引擎页面复用同一个 StateFlow。没有主动枚举设备，离开组合时取消收集。
        val flow = remember(binding) { optional { binding.devices.read() as? StateFlow<*> } } ?: return ENGINE
        val devices = flow.collectAsState().value as? List<*> ?: return ENGINE
        return optional {
            val item = devices.singleOrNull { binding.id.invoke(it) == selected } ?: return@optional ENGINE
            outputCell(binding.name.invoke(item) as String, binding.deviceName.invoke(item) as String)
        } ?: ENGINE
    }

    companion object {
        private const val ENGINE = 4
        private val headphones = Regex("""耳机|耳麦|耳機|耳麥|\b(?:headphones?|headsets?|earphones?|earbuds?)\b""", RegexOption.IGNORE_CASE)
        private val speakers = Regex("""扬声器|揚聲器|音箱|喇叭|\bspeakers?\b""", RegexOption.IGNORE_CASE)
        private val bluetooth = Regex("""蓝牙|藍牙|\bbluetooth\b""", RegexOption.IGNORE_CASE)

        /** 仅采信当前设备明确标注的类型，不能从品牌、设备排序或默认输出推断。 */
        internal fun outputCell(name: String, deviceName: String): Int {
            fun tagged(type: Regex) = type.containsMatchIn(name) || type.containsMatchIn(deviceName)
            if (tagged(bluetooth)) return 7
            val headset = tagged(headphones)
            val speaker = tagged(speakers)
            return when {
                headset == speaker -> ENGINE
                headset -> 5
                else -> 6
            }
        }

        // 可选信息不兼容时静默退回通用图标，异常信息可能包含设备名，不能写入日志。
        private inline fun <T> optional(block: () -> T): T? = try { block() }
            catch (_: Exception) { null }
            catch (_: LinkageError) { null }

        /** 从原生界面实际使用的 GETSTATIC → INVOKEVIRTUAL 指令对还原单例和读取方法。 */
        private fun reads(host: HostReflection, method: ClassFile.Member, owner: Class<*>, result: Class<*>): Set<Getter> {
            val type = owner.name.replace('.', '/')
            val descriptor = "()" + result.descriptorString()
            return method.instructions().zipWithNext().mapNotNull { (load, invoke) ->
                if (load.opcode() != 178 || invoke.opcode() != 182) return@mapNotNull null
                val instance = load.member() ?: return@mapNotNull null
                val call = invoke.member() ?: return@mapNotNull null
                if (instance.owner() != type || instance.descriptor() != owner.descriptorString() ||
                    call.owner() != type || call.descriptor() != descriptor) return@mapNotNull null
                val field = host.referencedField(instance)
                val getter = host.referencedMethod(call)
                require(Modifier.isStatic(field.modifiers) && !Modifier.isStatic(getter.modifiers))
                Getter(field, getter)
            }.toSet()
        }

        private fun composables(host: HostReflection, vararg names: String): List<ClassFile.Member> {
            val owner = host.typesWithMetadata(*names).single()
            return host.classFile(owner).methods().filter {
                it.descriptor().endsWith(")V") && it.descriptor().contains("Landroidx/compose/runtime/Composer;")
            }
        }

        /**
         * 构造参数名来自 Metadata，局部槽位来自真实 JVM 签名。只接受直接存入字段、
         * 再由无参 getter 原样返回的字符串，不按声明顺序猜测，也不需要构造真实设备。
         */
        internal fun deviceGetters(host: HostReflection, device: Class<*>): Map<String, Method> {
            val ctor = device.declaredConstructors.single { !it.isSynthetic }
            val names = host.constructorParameterNames(device, ctor.parameterCount)
            val descriptor = MethodType.methodType(Void.TYPE, ctor.parameterTypes.toList()).descriptorString()
            val file = host.classFile(device)
            val code = file.methods().single { it.name() == "<init>" && it.descriptor() == descriptor }.instructions()
            val slots = mutableMapOf<String, Int>()
            var next = 1
            ctor.parameterTypes.forEachIndexed { index, type ->
                if (type == String::class.java) check(slots.put(names[index], next) == null)
                next += if (type == java.lang.Long.TYPE || type == java.lang.Double.TYPE) 2 else 1
            }
            return listOf("id", "name", "deviceName").associateWith { name ->
                val slot = slots.getValue(name)
                val field = code.windowed(3).mapNotNull { (self, value, write) ->
                    val local = when (value.opcode()) {
                        25 -> value.operand() as? Int
                        in 42..45 -> value.opcode() - 42
                        else -> null
                    }
                    if (self.opcode() == 42 && local == slot && write.opcode() == 181)
                        write.member()?.takeIf { it.owner() == file.name() && it.descriptor() == "Ljava/lang/String;" }
                    else null
                }.single()
                val read = file.methods().single { m ->
                    val body = m.instructions()
                    !Modifier.isStatic(m.access()) && m.descriptor() == "()Ljava/lang/String;" &&
                        !m.name().matches(Regex("component[0-9]+")) &&
                        body.size == 3 && body[0].opcode() == 42 && body[1].opcode() == 180 &&
                        body[1].member() == field && body[2].opcode() == 176
                }
                host.method(device, read)
            }
        }

        fun prepare(host: HostReflection): NativeAudioIcons {
            val config = optional { host.type("com.xuncorp.voxzen.util.AppConfig") }
                ?: return NativeAudioIcons(null, null)
            val volume = optional {
                // 迷你栏与音频引擎页面必须读取同一个音量属性，任一入口出现歧义都保留原图标。
                fun volumeIn(vararg labels: String) = composables(host, *labels)
                    .flatMap { reads(host, it, config, java.lang.Float.TYPE) }.distinct().single()
                val menu = volumeIn("MiniPlayerMenu", "componentAlpha")
                require(menu == volumeIn("AudioEngineScreen", "VolumeItem"))
                menu
            }
            val output = optional {
                val monitor = host.type("com.xuncorp.voxzen.service.PlaybackMonitor")
                val device = host.type("com.xuncorp.pisces.PiscesPlayer\$Device")
                val fields = deviceGetters(host, device)
                val id = fields.getValue("id")
                // 只在同一设备选择组件中寻找当前设备 ID 和设备列表的读取点。
                val selector = composables(host, "AudioEngineScreen", "DevicesItem", "outputDevices").single { m ->
                    m.instructions().any { call ->
                        val ref = call.member()
                        call.opcode() == 182 && ref?.owner() == device.name.replace('.', '/') &&
                            ref.name() == id.name && ref.descriptor() == "()Ljava/lang/String;"
                    }
                }
                val selected = reads(host, selector, config, String::class.java).single()
                val devices = reads(host, selector, monitor, StateFlow::class.java).single()
                Output(selected, devices, id, fields.getValue("name"), fields.getValue("deviceName"))
            }
            return NativeAudioIcons(volume, output)
        }
    }
}
