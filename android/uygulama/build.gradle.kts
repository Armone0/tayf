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
        versionCode = 1
        versionName = "0.1"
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
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
            if (anahtar != null) signingConfig = signingConfigs.getByName("tayf")
        }
    }
    sourceSets["main"].kotlin.srcDir("src/main/kotlin")
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    lint { abortOnError = true }
    testOptions.unitTests {
        isIncludeAndroidResources = true  // ekranlar telefonsuz açılıp denenir (Robolectric)
        all { it.systemProperty("ekranlar", layout.buildDirectory.dir("ekranlar").get().asFile.path) }
    }
    dependenciesInfo { includeInApk = false }
}

kotlin {
    compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) }
}

dependencies {
    implementation(project(":cekirdek"))
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.16")
}
