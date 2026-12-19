package local.monochrome.widget;

public class UserConfigTest {
    static int checks;
    static void equal(Object a,Object b) { checks++; if (!a.equals(b)) throw new AssertionError(a+" != "+b); }
    static void reject(String username,String host,String port) {
        checks++;
        try { new UserConfig(username,host,port); } catch (IllegalArgumentException expected) { return; }
        throw new AssertionError("Accepted invalid config: "+username+" "+host+" "+port);
    }
    public static void main(String[] args) {
        equal(new UserConfig(" octocat "," EXAMPLE.org "," 443 ").endpoint(),"example.org:443");
        equal(new UserConfig("","","").endpoint(),"Server not configured");
        equal(new UserConfig("valid-name","[2001:db8::1]","2222").endpoint(),"[2001:db8::1]:2222");
        equal(new UserConfig("","127.0.0.1","1").port,1);
        equal(new UserConfig("","localhost","65535").port,65535);
        equal(new UserConfig("","пример.рф","22").host,"xn--e1afmkfd.xn--p1ai");
        for (String user:new String[]{"bad--name","-name","name-","a/b","a b","https://github.com/a",new String(new char[40]).replace('\0','a')})reject(user,"","22");
        for (String host:new String[]{"https://example.org","host:22","a/b","[::1","::not-ip","256.1.2.3","1.2.3","foo..com","foo.-com","foo.com/path","[example.org]"})reject("",host,"22");
        for (String port:new String[]{"0","65536","-1","no","","9999999999999999999"})reject("","example.org",port);
        System.out.println("UserConfigTest: "+checks+" checks passed");
    }
}
