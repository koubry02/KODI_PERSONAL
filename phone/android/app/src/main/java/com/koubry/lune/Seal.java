package com.koubry.lune;

import android.util.Base64;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.json.JSONObject;

/** The same sealed messages as phone/app/js/seal.js and resources/lib/phoneseal.py. */
final class Seal {
    private static final int BLOCK = 8160, FLAGS = Base64.URL_SAFE | Base64.NO_PADDING | Base64.NO_WRAP;
    private static final SecureRandom RANDOM = new SecureRandom();
    private final byte[] key, proof;
    final String pass;

    Seal(byte[] key) throws GeneralSecurityException {
        this.key = key;
        proof = hkdf(key, new byte[0], "proof", 32);
        pass = b64(hkdf(key, new byte[0], "pass", 16));
    }

    static String b64(byte[] data) { return Base64.encodeToString(data, FLAGS); }

    static byte[] random(int n) { byte[] out = new byte[n]; RANDOM.nextBytes(out); return out; }

    private static byte[] mac(byte[] key, byte[]... parts) throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        for (byte[] part : parts) mac.update(part);
        return mac.doFinal();
    }

    private static byte[] hkdf(byte[] key, byte[] salt, String info, int length) throws GeneralSecurityException {
        byte[] start = mac(salt.length == 0 ? new byte[32] : salt, key), name = info.getBytes(StandardCharsets.US_ASCII);
        ByteBuffer out = ByteBuffer.allocate(length);
        byte[] last = new byte[0];
        for (int i = 1; out.hasRemaining(); i++) {
            last = mac(start, last, name, new byte[] {(byte) i});
            out.put(last, 0, Math.min(last.length, out.remaining()));
        }
        return out.array();
    }

    private byte[] hide(byte[] nonce, byte[] text) throws GeneralSecurityException {
        byte[] out = new byte[text.length];
        for (int at = 0, block = 0; at < text.length; at += BLOCK, block++) {
            byte[] pad = hkdf(key, nonce, "text" + block, Math.min(BLOCK, text.length - at));
            for (int i = 0; i < pad.length; i++) out[at + i] = (byte) (text[at + i] ^ pad[i]);
        }
        return out;
    }

    String seal(String context, long n, JSONObject what) throws GeneralSecurityException {
        byte[] nonce = random(16), hidden = hide(nonce, what.toString().getBytes(StandardCharsets.UTF_8));
        byte[] good = mac(proof, (context + "|" + n + "|").getBytes(StandardCharsets.UTF_8), nonce, hidden);
        return n + "." + b64(ByteBuffer.allocate(48 + hidden.length).put(nonce).put(good).put(hidden).array());
    }

    static final class Opened {
        final long n;
        final JSONObject what;
        Opened(long n, JSONObject what) { this.n = n; this.what = what; }
    }

    /** Null when it was not made with our key for this moment. */
    Opened open(String context, String line) {
        try {
            int dot = line.indexOf('.');
            long n = Long.parseLong(line.substring(0, dot));
            ByteBuffer all = ByteBuffer.wrap(Base64.decode(line.substring(dot + 1), FLAGS));
            byte[] nonce = new byte[16], good = new byte[32];
            all.get(nonce).get(good);
            byte[] hidden = new byte[all.remaining()];
            all.get(hidden);
            byte[] want = mac(proof, (context + "|" + n + "|").getBytes(StandardCharsets.UTF_8), nonce, hidden);
            if (!MessageDigest.isEqual(good, want)) return null;
            return new Opened(n, new JSONObject(new String(hide(nonce, hidden), StandardCharsets.UTF_8)));
        } catch (Exception e) {
            return null;
        }
    }
}
