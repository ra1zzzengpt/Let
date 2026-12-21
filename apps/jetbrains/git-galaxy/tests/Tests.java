import dev.let.galaxy.Galaxy;
public class Tests {
    public static void main(String[] args) throws Exception {
        String a="a".repeat(40), b="b".repeat(40), c="c".repeat(40);
        String tail="\0Jan\0Alice\0\0init\0";
        Galaxy g=new Galaxy(a+"\0"+b+" "+c+"\0Feb\0Bob\0HEAD -> main\0merge\0"+b+"\0"+c+tail+c+"\0"+tail);
        assert g.stars.size()==3 && g.edges.size()==3;
        assert g.stars.getFirst().merge() && g.edges.get(1).merge();
        assert g.stars.getFirst().matches("main") && g.stars.getLast().matches("alice");
        assert g.stars.getLast().parents().isEmpty();
        assert new Galaxy(a+"\0"+b+tail).edges.isEmpty();
    }
}
