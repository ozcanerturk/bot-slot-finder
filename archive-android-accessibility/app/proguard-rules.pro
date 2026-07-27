# Keep the accessibility service so the system can bind to it after R8/shrinking.
-keep class com.slotfinder.app.service.SlotFinderAccessibilityService { *; }
