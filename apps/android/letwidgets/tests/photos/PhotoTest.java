package local.monochrome.widget;
import android.content.Context;
import android.net.Uri;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
public class PhotoTest {
    static int checks;
    static void check(boolean value) {checks++;if(!value)throw new AssertionError("Photo check "+checks);}
    static byte[] zip(String[] names,byte[][] contents) throws Exception {
        ByteArrayOutputStream bytes=new ByteArrayOutputStream();try(ZipOutputStream zip=new ZipOutputStream(bytes)){for(int i=0;i<names.length;i++){zip.putNextEntry(new ZipEntry(names[i]));zip.write(contents[i]);zip.closeEntry();}}return bytes.toByteArray();
    }
    static void archiveTests(Path temp,byte[] image,File exported) throws Exception {
        Context c=new Context(temp.resolve("zip-import").toFile());
        PhotoArchive.Result restored=PhotoArchive.importZip(c,new Uri(exported.toString()));
        check(restored.added==2&&restored.stopped.isEmpty());
        for(File f:PhotoStore.files(c))check(Arrays.equals(image,Files.readAllBytes(f.toPath())));
        byte[] mixed=zip(new String[]{"holiday/photo.png","other/photo.png","notes.txt","../escape.png","/absolute.png","C:\\escape.png","__MACOSX/._photo.png"},new byte[][]{image,image,new byte[]{1,2,3},image,image,image,image});
        PhotoArchive.Result result=PhotoArchive.read(c,new ByteArrayInputStream(mixed),10000,100000,100);
        check(result.added==2&&result.skipped==5&&result.stopped.isEmpty());check(!Files.exists(temp.resolve("escape.png")));
        int before=PhotoStore.files(c).size();
        byte[] large=zip(new String[]{"ok.png","huge.png"},new byte[][]{image,new byte[1001]});
        result=PhotoArchive.read(c,new ByteArrayInputStream(large),1000,100000,100);
        check(result.added==1&&!result.stopped.isEmpty());check(PhotoStore.files(c).size()==before+1);
        // Inflated sizes are enforced on directory data too, before closeEntry can drain it.
        byte[] directory=zip(new String[]{"folder/"},new byte[][]{new byte[2000]});
        result=PhotoArchive.read(c,new ByteArrayInputStream(directory),1000,100000,100);check(!result.stopped.isEmpty()&&result.added==0);
        byte[] pair=zip(new String[]{"a.png","b.png"},new byte[][]{image,image});
        result=PhotoArchive.read(c,new ByteArrayInputStream(pair),10000,image.length+1,100);check(result.added==1&&!result.stopped.isEmpty());
        result=PhotoArchive.read(c,new ByteArrayInputStream(pair),10000,100000,1);check(result.added==1&&!result.stopped.isEmpty());
        result=PhotoArchive.read(c,new ByteArrayInputStream(new byte[]{1,2,3}),10000,100000,100);check(result.added==0&&!result.stopped.isEmpty());
        // A bad CRC cannot publish even an otherwise decodable image.
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        try(ZipOutputStream zip=new ZipOutputStream(out)){ZipEntry e=new ZipEntry("photo.png");e.setMethod(ZipEntry.STORED);e.setSize(image.length);CRC32 crc=new CRC32();crc.update(image);e.setCrc(crc.getValue());zip.putNextEntry(e);zip.write(image);zip.closeEntry();}
        byte[] corrupt=out.toByteArray();corrupt[30+"photo.png".length()+image.length-1]^=1;
        result=PhotoArchive.read(c,new ByteArrayInputStream(corrupt),10000,100000,100);check(result.added==0&&!result.stopped.isEmpty());
        check(PhotoStore.directory(c).listFiles().length==PhotoStore.files(c).size()); // no temp leaks
    }
    public static void main(String[] args) throws Exception {
        check(PhotoRotation.index(0,-1,3)==2);check(PhotoRotation.index(2,1,3)==0);
        check(PhotoRotation.index(8,0,3)==2);check(PhotoRotation.index(0,-1,0)==0);
        check(PhotoRotation.index(Integer.MAX_VALUE,1,3)>=0);
        check(!PhotoRotation.due(10000,0,0));check(!PhotoRotation.due(999,0,1000));
        check(PhotoRotation.due(1000,0,1000));check(PhotoRotation.due(0,1000,1000));
        check(PhotoRotation.interval(0)==0);check(PhotoRotation.interval(1)==900000);
        check(PhotoRotation.interval(Integer.MAX_VALUE)==604800000);
        Path temp=Paths.get(args[0]);Context context=new Context(temp.toFile());
        Path source=temp.resolve("original.png");
        javax.imageio.ImageIO.write(new java.awt.image.BufferedImage(3,2,java.awt.image.BufferedImage.TYPE_INT_RGB),"png",source.toFile());
        byte[] bytes=Files.readAllBytes(source);
        PhotoStore.add(context,new Uri(source.toString()));PhotoStore.add(context,new Uri(source.toString()));
        List<File> files=PhotoStore.files(context);check(files.size()==2);check(!files.get(0).equals(files.get(1)));
        check(Arrays.equals(bytes,Files.readAllBytes(files.get(0).toPath())));
        check(PhotoStore.find(context,"../original.png")==null);
        Files.write(temp.resolve("bad.png"),new byte[]{1,2,3});
        try{PhotoStore.add(context,new Uri(temp.resolve("bad.png").toString()));throw new AssertionError();}catch(IOException expected){}
        check(PhotoStore.files(context).size()==2);
        check(PhotoStore.directory(context).listFiles().length==2); // failed import leaves no partial file
        Files.delete(source);check(files.get(0).isFile()); // independent private copies
        File archive=temp.resolve("archive.zip").toFile();PhotoStore.export(context,new Uri(archive.toString()));
        try(ZipFile zip=new ZipFile(archive)){check(zip.size()==2);for(File file:files){ZipEntry entry=zip.getEntry(file.getName());check(entry!=null);ByteArrayOutputStream out=new ByteArrayOutputStream();try(InputStream in=zip.getInputStream(entry)){byte[] b=new byte[1024];int n;while((n=in.read(b))!=-1)out.write(b,0,n);}check(Arrays.equals(bytes,out.toByteArray()));}}
        archiveTests(temp,bytes,archive);
        for(File f:files)f.delete();
        try{PhotoStore.export(context,new Uri(temp.resolve("empty.zip").toString()));throw new AssertionError();}catch(IOException expected){}
        check(!Files.exists(temp.resolve("empty.zip")));
        System.out.println("PhotoTest: "+checks+" checks passed (rotation, private copies, invalid import cleanup, ZIP roundtrip, nested/unsafe paths, size limits, CRC errors)");
    }
}
