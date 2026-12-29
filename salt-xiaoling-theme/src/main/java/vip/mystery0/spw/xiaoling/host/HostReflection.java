/*
 * 改编自 Mystery00/spw-navidrome-plugin，遵循 MIT 许可。
 * Copyright (c) 2026 Mystery0 M.
 * 详见 THIRD_PARTY.md 与 licenses/navidrome-MIT.txt。
 */
package vip.mystery0.spw.xiaoling.host;

import java.io.*;
import java.lang.reflect.*;
import java.nio.file.*;
import java.util.*;
import java.util.function.Predicate;
import java.util.zip.ZipFile;

/** 宿主结构索引；只按原始 Metadata 语义和唯一结构选择，不保存混淆名称映射。 */
public final class HostReflection {
    private record Entry(String name, List<String> metadata, int kind) {}

    private final ClassLoader loader;
    private final List<Entry> entries;
    private final List<Path> archives;
    private final Map<Class<?>, ClassFile> code = new HashMap<>();
    private final Map<String, Class<?>> types = new HashMap<>();
    private static final ClassValue<List<Entry>> INDEX =
            new ClassValue<>() {
                protected List<Entry> computeValue(Class<?> anchor) {
                    try {
                        return index(
                                Path.of(
                                        anchor.getProtectionDomain()
                                                .getCodeSource()
                                                .getLocation()
                                                .toURI()));
                    } catch (Exception e) {
                        throw new IllegalStateException("Cannot index host metadata", e);
                    }
                }
            };

    public HostReflection(ClassLoader loader, Class<?> anchor) {
        this.loader = loader;
        entries = INDEX.get(anchor);
        try {
            archives = List.of(Path.of(anchor.getProtectionDomain().getCodeSource().getLocation().toURI()));
        } catch (Exception failure) {
            throw new IllegalStateException("Cannot resolve host archive", failure);
        }
    }

    public HostReflection(ClassLoader loader, Collection<Path> archives) throws IOException {
        this.loader = loader;
        this.archives = List.copyOf(archives);
        List<Entry> all = new ArrayList<>();
        for (Path p : archives) all.addAll(index(p));
        entries = List.copyOf(all);
    }

    public record CallSite(String caller, int count) {}

    // 主题可以随时停用，不让旧会话继续占用磁盘和处理器。
    private static void checkActive() {
        if (Thread.currentThread().isInterrupted())
            throw new java.util.concurrent.CancellationException("Host discovery cancelled");
    }

    /**
     * 读取宿主归档中的真实 invoke 指令，不执行任何候选方法。
     * 自身类中的重组回调不属于外部调用点；外部存在多个位置时调用方必须拒绝安装。
     */
    public List<CallSite> externalCallSites(Method target) throws IOException {
        String owner = target.getDeclaringClass().getName().replace('.', '/');
        String descriptor = java.lang.invoke.MethodType.methodType(
                target.getReturnType(), target.getParameterTypes()).descriptorString();
        ClassFile.MemberRef reference = new ClassFile.MemberRef(owner, target.getName(), descriptor);
        List<CallSite> found = new ArrayList<>();
        for (Path archive : archives) {
            if (Files.isDirectory(archive)) {
                try (var paths = Files.walk(archive)) {
                    for (Path p : paths.filter(f -> f.toString().endsWith(".class")).toList()) {
                        inspectCalls(Files.readAllBytes(p), reference, owner, found);
                    }
                }
            } else {
                try (var zip = new ZipFile(archive.toFile())) {
                    var iterator = zip.entries();
                    while (iterator.hasMoreElements()) {
                        checkActive();
                        var entry = iterator.nextElement();
                        if (!entry.getName().endsWith(".class") || entry.getName().startsWith("META-INF/")) continue;
                        try (var input = zip.getInputStream(entry)) {
                            inspectCalls(input.readAllBytes(), reference, owner, found);
                        }
                    }
                }
            }
        }
        return List.copyOf(found);
    }

    /** 多个局部皮肤入口只扫描一次宿主归档，避免每个控件重复读取全部类。 */
    public Map<Method, List<CallSite>> externalCallSites(Collection<Method> targets) throws IOException {
        Map<ClassFile.MemberRef, Method> refs = new HashMap<>();
        Map<Method, List<CallSite>> found = new LinkedHashMap<>();
        for (Method target : targets) {
            refs.put(new ClassFile.MemberRef(target.getDeclaringClass().getName().replace('.', '/'),
                    target.getName(), java.lang.invoke.MethodType.methodType(target.getReturnType(),
                    target.getParameterTypes()).descriptorString()), target);
            found.put(target, new ArrayList<>());
        }
        for (Path archive : archives) {
            try (var zip = new ZipFile(archive.toFile())) {
                var iterator = zip.entries();
                while (iterator.hasMoreElements()) {
                    checkActive();
                    var entry = iterator.nextElement();
                    if (!entry.getName().endsWith(".class") || entry.getName().startsWith("META-INF/")) continue;
                    byte[] bytes;
                    try (var input = zip.getInputStream(entry)) { bytes = input.readAllBytes(); }
                    var header = ClassFile.metadata(bytes);
                    var relevant = refs.keySet().stream().filter(header::referencesMethod).toList();
                    if (relevant.isEmpty()) continue;
                    var file = ClassFile.read(bytes);
                    for (var ref : relevant) {
                        // 同类调用也可用：明确指定唯一调用者，仍不包含来自模组的反射调用。
                        int count = 0;
                        for (var method : file.methods()) for (var instruction : method.instructions())
                            if (instruction.opcode() >= 182 && instruction.opcode() <= 185 && ref.equals(instruction.member())) count++;
                        if (count > 0) found.get(refs.get(ref)).add(new CallSite(file.name().replace('/', '.'), count));
                    }
                }
            }
        }
        return found;
    }

    private static void inspectCalls(byte[] bytes, ClassFile.MemberRef target, String owner,
                                     List<CallSite> result) throws IOException {
        ClassFile header = ClassFile.metadata(bytes);
        if (header.name().equals(owner) || !header.referencesMethod(target)) return;
        ClassFile file = ClassFile.read(bytes);
        int count = 0;
        for (ClassFile.Member method : file.methods()) {
            for (ClassFile.Instruction instruction : method.instructions()) {
                if (instruction.opcode() >= 182 && instruction.opcode() <= 185
                        && target.equals(instruction.member())) count++;
            }
        }
        if (count > 0) result.add(new CallSite(file.name().replace('/', '.'), count));
    }

    private static List<Entry> index(Path path) throws IOException {
        List<Entry> result = new ArrayList<>();
        if (Files.isDirectory(path)) {
            try (var files = Files.walk(path)) {
                for (Path p : files.filter(f -> f.toString().endsWith(".class")).toList())
                    add(result, Files.readAllBytes(p));
            }
        } else
            try (var zip = new ZipFile(path.toFile())) {
                var files = zip.entries();
                while (files.hasMoreElements()) {
                    checkActive();
                    var e = files.nextElement();
                    String n = e.getName();
                    if (!n.endsWith(".class") || n.startsWith("META-INF/")) continue;
                    try (var in = zip.getInputStream(e)) {
                        add(result, in.readAllBytes());
                    }
                }
            }
        return List.copyOf(result);
    }

    private static void add(List<Entry> entries, byte[] bytes) throws IOException {
        ClassFile file = ClassFile.metadata(bytes);
        if (!file.metadataStrings().isEmpty())
            entries.add(
                    new Entry(
                            file.name().replace('/', '.'),
                            file.metadataStrings(),
                            file.metadataKind()));
    }

    /** 用宿主随包保留的语义标记验证归档，避免依赖某个内部服务的类名。 */
    public boolean containsAny(String... markers) {
        var needles = Set.of(markers);
        return entries.stream().anyMatch(e -> e.metadata.stream().anyMatch(needles::contains));
    }

    public synchronized Class<?> type(String originalName) throws ReflectiveOperationException {
        String name = originalName.replace('/', '.');
        Class<?> cached = types.get(name);
        if (cached != null) return cached;
        String descriptor = "L" + name.replace('.', '/') + ";";
        List<Entry> matches =
                entries.stream()
                        .filter(e -> e.kind == 1 && e.metadata.getFirst().equals(descriptor))
                        .toList();
        Class<?> result;
        if (matches.size() == 1) result = Class.forName(matches.getFirst().name, false, loader);
        else if (matches.isEmpty()) result = Class.forName(name, false, loader);
        else throw new ReflectiveOperationException("Ambiguous host type: " + name);
        types.put(name, result);
        return result;
    }

    public List<Class<?>> typesWithMetadata(String... tokens) throws ReflectiveOperationException {
        List<Class<?>> result = new ArrayList<>();
        for (Entry e : entries)
            if (e.metadata.containsAll(List.of(tokens)))
                result.add(Class.forName(e.name, false, loader));
        return List.copyOf(result);
    }

    private List<List<String>> parameterLists(Class<?> owner, String function, int parameterCount)
            throws Exception {
        ClassFile metadata = classFile(owner);
        Class<?> decoder =
                Class.forName(
                        "kotlin.reflect.jvm.internal.impl.metadata.jvm.deserialization.JvmProtoBufUtil",
                        false,
                        loader);
        Object pair =
                decoder.getMethod(metadata.metadataKind() == 1 ? "readClassDataFrom" : "readPackageDataFrom",
                                String[].class, String[].class)
                        .invoke(
                                null,
                                metadata.metadataData().toArray(String[]::new),
                                metadata.metadataStrings().toArray(String[]::new));
        Object resolver = pair.getClass().getMethod("getFirst").invoke(pair);
        Object proto = pair.getClass().getMethod("getSecond").invoke(pair);
        List<?> constructors =
                (List<?>) proto.getClass().getMethod(function == null ? "getConstructorList" : "getFunctionList").invoke(proto);
        List<List<String>> matches = new ArrayList<>();
        for (Object constructor : constructors) {
            if (function != null) {
                int id = (Integer) constructor.getClass().getMethod("getName").invoke(constructor);
                if (!function.equals(resolver.getClass().getMethod("getString", int.class).invoke(resolver, id)))
                    continue;
            }
            List<?> parameters =
                    (List<?>)
                            constructor
                                    .getClass()
                                    .getMethod("getValueParameterList")
                                    .invoke(constructor);
            if (parameters.size() != parameterCount) continue;
            List<String> names = new ArrayList<>();
            for (Object parameter : parameters) {
                int index = (Integer) parameter.getClass().getMethod("getName").invoke(parameter);
                names.add(
                        (String)
                                resolver.getClass()
                                        .getMethod("getString", int.class)
                                        .invoke(resolver, index));
            }
            matches.add(List.copyOf(names));
        }
        return matches;
    }

    /** 只依据元数据里的形参语义解析位置，相同形参数量存在多个声明时不猜。 */
    public List<String> functionParameters(Class<?> owner, String function, int size) throws Exception {
        var matches = parameterLists(owner, function, size);
        if (matches.size() != 1)
            throw new ReflectiveOperationException("Ambiguous parameter metadata: " + function);
        return matches.getFirst();
    }

    public List<String> constructorParameterNames(Class<?> owner, int parameterCount) throws Exception {
        var matches = parameterLists(owner, null, parameterCount);
        if (matches.size() != 1)
            throw new ReflectiveOperationException(
                    "Ambiguous constructor metadata: " + owner.getName());
        return matches.getFirst();
    }

    public synchronized ClassFile classFile(Class<?> type) throws IOException {
        ClassFile file = code.get(type);
        if (file == null) {
            file = ClassFile.read(type);
            code.put(type, file);
        }
        return file;
    }

    public static Method uniqueMethod(Class<?> owner, Predicate<Method> predicate, String label)
            throws ReflectiveOperationException {
        List<Method> methods = Arrays.stream(owner.getDeclaredMethods()).filter(predicate).toList();
        if (methods.size() != 1)
            throw new ReflectiveOperationException(
                    "Expected unique " + label + ", found " + methods.size());
        Method result = methods.getFirst();
        result.setAccessible(true);
        return result;
    }

    public static Field uniqueField(Class<?> owner, Predicate<Field> predicate, String label)
            throws ReflectiveOperationException {
        List<Field> fields = Arrays.stream(owner.getDeclaredFields()).filter(predicate).toList();
        if (fields.size() != 1)
            throw new ReflectiveOperationException(
                    "Expected unique " + label + ", found " + fields.size());
        Field result = fields.getFirst();
        result.setAccessible(true);
        return result;
    }

    public Method method(Class<?> owner, ClassFile.Member member)
            throws ReflectiveOperationException {
        return exactMethod(owner, member.name(), member.descriptor());
    }

    public Method referencedMethod(ClassFile.MemberRef ref) throws ReflectiveOperationException {
        Class<?> owner = Class.forName(ref.owner().replace('/', '.'), false, loader);
        return exactMethod(owner, ref.name(), ref.descriptor());
    }

    private static Method exactMethod(Class<?> owner, String name, String descriptor)
            throws ReflectiveOperationException {
        // JVM 允许同名同参但返回类型不同；getDeclaredMethod 无法表达完整的匹配条件。
        return uniqueMethod(
                owner,
                method ->
                        method.getName().equals(name)
                                && java.lang.invoke.MethodType.methodType(
                                                method.getReturnType(), method.getParameterTypes())
                                        .descriptorString()
                                        .equals(descriptor),
                "method " + name + descriptor);
    }

    public Field referencedField(ClassFile.MemberRef ref) throws ReflectiveOperationException {
        Class<?> owner = Class.forName(ref.owner().replace('/', '.'), false, loader);
        return uniqueField(
                owner,
                field ->
                        field.getName().equals(ref.name())
                                && field.getType().descriptorString().equals(ref.descriptor()),
                "field " + ref.name() + ref.descriptor());
    }
}
