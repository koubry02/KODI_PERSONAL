package com.koubry.lune;

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.Closeable;
import java.io.DataInputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.net.URI;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

/** A small WebSocket line, text only. Android has none of its own. */
final class Wire implements Closeable {
    private final Socket socket;
    private final DataInputStream in;
    private final OutputStream out;
    int code = 1006;            // why the other side closed

    Wire(String host, String protocols) throws IOException {
        URI at = URI.create(host);
        int port = at.getPort() > 0 ? at.getPort() : 443;
        Socket plain = new Socket();
        SSLSocket tls = null;
        try {
            plain.connect(new InetSocketAddress(at.getHost(), port), 8000);
            plain.setTcpNoDelay(true);
            tls = (SSLSocket) ((SSLSocketFactory) SSLSocketFactory.getDefault()).createSocket(plain, at.getHost(), port, true);
            tls.setSoTimeout(8000);
            tls.startHandshake();
            if (!HttpsURLConnection.getDefaultHostnameVerifier().verify(at.getHost(), tls.getSession())) throw new IOException("not " + at.getHost());
            socket = tls;
            in = new DataInputStream(new BufferedInputStream(tls.getInputStream()));
            out = tls.getOutputStream();
            String key = Base64.getEncoder().encodeToString(Seal.random(16));
            out.write(("GET /live HTTP/1.1\r\nHost: " + at.getAuthority() + "\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\n"
                    + "Sec-WebSocket-Key: " + key + "\r\nSec-WebSocket-Protocol: " + protocols + "\r\nUser-Agent: Lune\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
            String first = line(), want = Base64.getEncoder().encodeToString(MessageDigest.getInstance("SHA-1")
                    .digest((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").getBytes(StandardCharsets.US_ASCII)));
            boolean good = false;
            for (String next = line(); !next.isEmpty(); next = line()) {
                if (next.toLowerCase(java.util.Locale.ROOT).startsWith("sec-websocket-accept:")) good = next.substring(21).trim().equals(want);
            }
            if (!first.contains(" 101") || !good) throw new IOException("no line: " + first);
        } catch (Exception e) {
            if (tls != null) tls.close();
            plain.close();
            throw e instanceof IOException ? (IOException) e : new IOException(e);
        }
    }

    private String line() throws IOException {
        StringBuilder text = new StringBuilder();
        for (int c = in.readUnsignedByte(); c != '\n'; c = in.readUnsignedByte()) {
            if (c != '\r') text.append((char) c);
            if (text.length() > 8192) throw new IOException("long line");
        }
        return text.toString();
    }

    void patience(int ms) throws IOException { socket.setSoTimeout(ms); }

    private synchronized void frame(int kind, byte[] data) throws IOException {
        ByteBuffer head = ByteBuffer.allocate(14).put((byte) (0x80 | kind));
        if (data.length < 126) head.put((byte) (0x80 | data.length));
        else if (data.length < 65536) head.put((byte) 0xFE).putShort((short) data.length);
        else head.put((byte) 0xFF).putLong(data.length);
        byte[] mask = Seal.random(4), hidden = new byte[data.length];
        head.put(mask);
        for (int i = 0; i < data.length; i++) hidden[i] = (byte) (data[i] ^ mask[i & 3]);
        out.write(head.array(), 0, head.position());
        out.write(hidden);
        out.flush();
    }

    void send(String text) throws IOException { frame(1, text.getBytes(StandardCharsets.UTF_8)); }

    /** The next text. SocketTimeoutException: nothing yet, ask again. Any other: the line is over. */
    String read() throws IOException {
        int first = in.readUnsignedByte();
        try { return read(first); } catch (SocketTimeoutException e) { throw new IOException("stuck", e); }
    }

    private String read(int first) throws IOException {
        ByteArrayOutputStream text = new ByteArrayOutputStream();
        for (;; first = in.readUnsignedByte()) {
            int size = in.readUnsignedByte() & 127, kind = first & 15;
            long length = size == 126 ? in.readUnsignedShort() : size == 127 ? in.readLong() : size;
            if (length < 0 || length + text.size() > 4 << 20) throw new IOException("too big");
            byte[] data = new byte[(int) length];
            in.readFully(data);
            if (kind == 8) {
                if (data.length >= 2) code = (data[0] & 255) << 8 | data[1] & 255;
                throw new IOException("closed " + code);
            }
            if (kind == 9) frame(10, data);
            if (kind > 1) continue;
            text.write(data, 0, data.length);
            if ((first & 128) != 0) return new String(text.toByteArray(), StandardCharsets.UTF_8);
        }
    }

    @Override public void close() {
        try { socket.close(); } catch (IOException e) { /* gone already */ }
    }
}
