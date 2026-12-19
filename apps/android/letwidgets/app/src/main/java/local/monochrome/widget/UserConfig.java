package local.monochrome.widget;

import java.net.IDN;
import java.net.URI;
import java.util.Locale;

/** Validated user input; validation never resolves DNS or opens a connection. */
final class UserConfig {
    final String username, host;
    final int port;
    UserConfig(String username, String host, String port) {
        this.username = username.trim();
        if (!this.username.isEmpty() && (!this.username.matches("[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?") || this.username.contains("--")))
            throw new IllegalArgumentException("Enter a GitHub username, not a profile URL.");
        String value = host.trim();
        if (value.startsWith("[") && value.endsWith("]") && value.contains(":")) value = value.substring(1, value.length()-1);
        if (!value.isEmpty()) {
            if (value.contains(":")) {
                try {
                    if (value.contains("%") || new URI("tcp://[" + value + "]:1").getHost() == null) throw new Exception();
                } catch (Exception e) { throw new IllegalArgumentException("Enter a valid IPv6 address."); }
            } else {
                try { value = IDN.toASCII(value).toLowerCase(Locale.ROOT); }
                catch (IllegalArgumentException e) { throw new IllegalArgumentException("Enter a valid server hostname or IP address."); }
                if (value.length() > 253 || !value.matches("[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?"))
                    throw new IllegalArgumentException("Server must be a hostname or IP, without a URL or port.");
                for (String label : value.split("\\."))
                    if (label.length() > 63 || !label.matches("[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"))
                        throw new IllegalArgumentException("Invalid hostname label.");
                if (value.matches("[0-9.]+")) {
                    String[] octets = value.split("\\.");
                    if (octets.length != 4) throw new IllegalArgumentException("Invalid IPv4 address.");
                    for (String octet : octets)
                        if (octet.length()>3 || Integer.parseInt(octet)>255) throw new IllegalArgumentException("Invalid IPv4 address.");
                }
            }
        }
        this.host = value;
        int number;
        try { number = port.trim().isEmpty() && value.isEmpty() ? 22 : Integer.parseInt(port.trim()); }
        catch (NumberFormatException e) { throw new IllegalArgumentException("Port must be a number from 1 to 65535."); }
        if (number < 1 || number > 65535) throw new IllegalArgumentException("Port must be from 1 to 65535.");
        this.port = number;
    }
    String endpoint() { return host.isEmpty() ? "Server not configured" : (host.contains(":") ? "["+host+"]" : host) + ":" + port; }
}
