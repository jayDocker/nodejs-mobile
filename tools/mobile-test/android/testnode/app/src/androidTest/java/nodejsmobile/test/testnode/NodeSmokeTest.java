package nodejsmobile.test.testnode;

import android.content.Context;
import android.content.Intent;

import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.junit.Test;
import org.junit.runner.RunWith;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.UUID;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

/**
 * Emulator smoke: launches MainActivity with smoke.js, then asserts the
 * per-launch verdict file that the native layer writes. The verdict is PASS
 * only if Node booted, ran the script and exited 0.
 */
@RunWith(AndroidJUnit4.class)
public class NodeSmokeTest {

    private static final int VERDICT_TIMEOUT_MS = 240_000;
    private static final int POLL_INTERVAL_MS = 1_000;

    @Test
    public void nodeBootsAndRunsSmokeScript() throws Exception {
        Context appCtx = InstrumentationRegistry.getInstrumentation().getTargetContext();
        Context testCtx = InstrumentationRegistry.getInstrumentation().getContext();

        File filesDir = appCtx.getFilesDir();
        File testDir = new File(filesDir, "test");
        testDir.mkdirs();

        copyAsset(testCtx, "smoke.js", new File(testDir, "smoke.js"));

        String token = UUID.randomUUID().toString().substring(0, 8);
        File verdictFile = new File(filesDir, "result-" + token + ".txt");
        if (verdictFile.exists()) {
            assertTrue("stale verdict file could not be removed", verdictFile.delete());
        }

        Intent intent = new Intent(appCtx, MainActivity.class);
        intent.putExtra("nodeargs", new File(testDir, "smoke.js").getAbsolutePath());
        intent.putExtra("runtoken", token);

        try (ActivityScenario<MainActivity> ignored = ActivityScenario.launch(intent)) {
            long deadline = System.currentTimeMillis() + VERDICT_TIMEOUT_MS;
            while (System.currentTimeMillis() < deadline) {
                if (verdictFile.exists()) {
                    assertEquals("node smoke verdict", "PASS", readAll(verdictFile).trim());
                    return;
                }
                Thread.sleep(POLL_INTERVAL_MS);
            }
        }
        fail("no verdict file after " + (VERDICT_TIMEOUT_MS / 1000)
                + "s - node did not finish (see logcat tag TestNode)");
    }

    private static void copyAsset(Context testCtx, String name, File dest) throws IOException {
        try (InputStream in = testCtx.getAssets().open(name);
             OutputStream out = new FileOutputStream(dest)) {
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) != -1) out.write(buf, 0, n);
        }
    }

    private static String readAll(File f) throws IOException {
        try (InputStream in = new FileInputStream(f)) {
            StringBuilder sb = new StringBuilder();
            byte[] buf = new byte[4096];
            int n;
            while ((n = in.read(buf)) != -1) sb.append(new String(buf, 0, n, "UTF-8"));
            return sb.toString();
        }
    }
}
