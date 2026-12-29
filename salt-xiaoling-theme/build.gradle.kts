import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    kotlin("jvm") version "2.4.20"
    kotlin("plugin.compose") version "2.4.20"
}

group = "vip.mystery0.spw.xiaoling"
version = "1.4.0"

java {
    sourceCompatibility = JavaVersion.VERSION_25
    targetCompatibility = JavaVersion.VERSION_25
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(25)
}

// 运行时依赖都由 SPW 提供。原生解码库只在本地离屏测试时使用。
dependencies {
    compileOnly(kotlin("stdlib"))
    compileOnly("com.github.Moriafly.spw-workshop-api:spw-workshop-api:0.1.0-dev23") {
        isTransitive = false
    }
    compileOnly("org.pf4j:pf4j:3.12.0")
    compileOnly("org.jetbrains.compose.runtime:runtime-desktop:1.12.2")
    compileOnly("org.jetbrains.compose.foundation:foundation-desktop:1.12.2")
    compileOnly("org.jetbrains.compose.ui:ui-desktop:1.12.2")
    testRuntimeOnly(kotlin("reflect"))
    testRuntimeOnly("org.jetbrains.skiko:skiko-awt-runtime-windows-x64:0.150.2")
}

configurations.testImplementation {
    extendsFrom(configurations.compileOnly.get())
}

val nativeChecks = listOf("NativeSkinCheck", "NativePaletteCheck", "NativeThemeAssetsCheck", "CompatibilityCheck")
    .map { entry ->
        tasks.register<JavaExec>(entry.replaceFirstChar { it.lowercase() }) {
            group = "verification"
            dependsOn(tasks.testClasses)
            mainClass.set("${project.group}.host.$entry")
            classpath = sourceSets.test.get().runtimeClasspath
            enableAssertions = true
            systemProperty("java.awt.headless", "true")
            systemProperty("skiko.renderApi", "SOFTWARE")
            jvmArgs("--enable-native-access=ALL-UNNAMED")
        }
    }

tasks.test {
    // 测试是可独立执行的回归检查，统一接入标准 test 和 check。
    failOnNoDiscoveredTests = false
    dependsOn(nativeChecks)
}

tasks.withType<AbstractArchiveTask>().configureEach {
    includeEmptyDirs = false
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
    duplicatesStrategy = DuplicatesStrategy.FAIL
}

tasks.jar {
    manifest.attributes(
        "Plugin-Id" to project.group.toString(),
        "Plugin-Class" to "${project.group}.XiaolingPlugin",
        "Plugin-Version" to project.version.toString(),
        "Plugin-Name" to "小零 · 零点调频",
        "Plugin-Provider" to "Mystery0",
        "Plugin-Description" to "小零《收工以后》日夜插画与封面贴纸，支持分项降级和兼容性自检。",
        "Plugin-Has-Config" to "true",
        "Plugin-Permissions" to "class-transform",
    )
}

// 和 Navidrome 一致，在顶层及 classes 下各保留同一份清单，支持模组导入和运行。
val plugin = tasks.register<Zip>("plugin") {
    group = "build"
    dependsOn(tasks.jar)
    archiveFileName.set("plugin-${project.group}-${project.version}.spmod")
    destinationDirectory.set(layout.buildDirectory.dir("libs"))
    val content = zipTree(tasks.jar.get().archiveFile)
    from(content) { include("META-INF/MANIFEST.MF") }
    from(content) { into("classes") }
    from("LICENSE", "THIRD_PARTY.md")
}

tasks.assemble { dependsOn(plugin) }
