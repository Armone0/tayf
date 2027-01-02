plugins {
    id("org.jetbrains.kotlin.jvm")
}

kotlin {
    compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) }
}
java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}

dependencies {
    compileOnly("org.json:json:20240303")  // Android'de sistemle gelir
    testImplementation("org.json:json:20240303")
    testImplementation(kotlin("test"))
}

tasks.test {
    useJUnitPlatform()
    // python testler/mobil_yap.py ornek android/build/ornek
    systemProperty("ornek", rootProject.layout.buildDirectory.dir("ornek").get().asFile.path)
    systemProperty("katalog", rootProject.file("uygulama/src/main/assets/tayf.json").path)
    testLogging { showStandardStreams = true }
}
