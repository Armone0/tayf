plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "tayf.mobil"
    compileSdk = 35

    defaultConfig {
        applicationId = "io.github.armone0.tayf"
        minSdk = 29  // Android 10: galeriye izin istemeden kaydedilir
        targetSdk = 35
        versionCode = 9
        versionName = "0.9"
        // Öykünücüde denemek için: -PtayfAbi=x86_64
        ndk.abiFilters += providers.gradleProperty("tayfAbi").getOrElse("arm64-v8a")
    }

    // İmza anahtarı depoda durmaz. Yeri -PtayfAnahtar=... ile verilir; verilmezse sürüm imzasız çıkar.
    val anahtar = providers.gradleProperty("tayfAnahtar").orNull
    if (anahtar != null) signingConfigs.create("tayf") {
        storeFile = file(anahtar)
        storePassword = providers.environmentVariable("TAYF_ANAHTAR_PAROLA").get()
        keyAlias = "tayf"
        keyPassword = storePassword
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard.pro")
            if (anahtar != null) signingConfig = signingConfigs.getByName("tayf")
        }
    }
    sourceSets["main"].kotlin.srcDir("src/main/kotlin")
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    packaging.jniLibs.useLegacyPackaging = true  // sıkışık kalsın: APK 20 MB küçülür
    lint { abortOnError = true }
    testOptions.unitTests {
        isIncludeAndroidResources = true  // ekranlar telefonsuz açılıp denenir (Robolectric)
        all { it.systemProperty("ekranlar", layout.buildDirectory.dir("ekranlar").get().asFile.path) }
    }
    dependenciesInfo { includeInApk = false }
}

// Akana ile Umay'ın yazı tipleri masaüstündekiler; ikinci kopyaları tutulmaz
val yaziTipleri by tasks.registering(Sync::class) {
    from(rootProject.file("../tayf/yazi_tipi")) {
        for (ad in listOf("BebasNeue", "Caveat", "Lora", "Montserrat", "Oswald", "Pacifico", "PlayfairDisplay", "Poppins")) include("$ad-Regular.ttf", "$ad-Bold.ttf", "$ad-OFL.txt")
        include("PlayfairDisplay-Italic.ttf")
    }
    into(layout.buildDirectory.dir("yaziTipleri"))
}

// Kişi ve manzara modelleri de öyle
val modeller by tasks.registering(Sync::class) {
    from(rootProject.file("../tayf/model")) { include("kisi.onnx", "kisi-LISANS.txt", "manzara.onnx", "manzara-LISANS.txt") }
    into(layout.buildDirectory.dir("modeller"))
}
android.sourceSets["main"].assets.srcDir(layout.buildDirectory.dir("modeller"))
android.sourceSets["main"].assets.srcDir(layout.buildDirectory.dir("yaziTipleri"))
tasks.named("preBuild") { dependsOn(yaziTipleri, modeller) }

kotlin {
    compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) }
}

dependencies {
    implementation(project(":cekirdek"))
    implementation("com.microsoft.onnxruntime:onnxruntime-android:1.32.0")  // kişi ve manzara maskesi
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.16")
}
