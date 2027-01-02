pluginManagement {
    repositories {
        google {
            content {  // ötekiler Maven Central'dan
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositories {
        google {
            content {  // ötekiler Maven Central'dan
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
        mavenCentral()
    }
}
rootProject.name = "tayf-android"
include("cekirdek")
// Hesap testleri Android SDK'sı olmadan da çalışsın: gradlew -PyalnizCekirdek :cekirdek:test
if (!providers.gradleProperty("yalnizCekirdek").isPresent) include("uygulama")
