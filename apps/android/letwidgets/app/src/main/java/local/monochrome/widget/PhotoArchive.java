package local.monochrome.widget;
import android.content.Context;
import android.net.Uri;
import java.io.*;
import java.util.Locale;
import java.util.zip.*;
/** Stream entries into generated private names. Never extract archive paths. */
final class PhotoArchive {
    static final long IMAGE_LIMIT=100L*1024*1024,TOTAL_LIMIT=512L*1024*1024;
    static final int ENTRY_LIMIT=1000;
    static final class Result {
        int added,skipped;String stopped="";
        String message(){return added+" photos imported"+(skipped>0?" · "+skipped+" skipped":"")+(stopped.isEmpty()?"":" · Stopped: "+stopped);}
    }
    static Result importZip(Context c,Uri uri) throws IOException {
        InputStream input=c.getContentResolver().openInputStream(uri);
        if(input==null)throw new IOException("Cannot open ZIP");
        return read(c,input,IMAGE_LIMIT,TOTAL_LIMIT,ENTRY_LIMIT);
    }
    static boolean ignored(String name) {
        String n=name.replace('\\','/');
        if(n.startsWith("/")||n.matches("^[A-Za-z]:.*"))return true;
        for(String part:n.split("/"))if(part.equals("..")||part.startsWith(".")||part.equals("__MACOSX"))return true;
        return false;
    }
    static String extension(String name) {
        String n=name.toLowerCase(Locale.ROOT);String ext=n.substring(n.lastIndexOf('.')+1);
        if(ext.equals("jpeg"))return "jpg";if(ext.equals("heif"))return "heic";
        return ext.matches("jpg|png|webp|heic|gif")?ext:"img";
    }
    static Result read(Context c,InputStream input,long perEntry,long totalLimit,int maxEntries) throws IOException {
        Result result=new Result();long total=0;int entries=0;
        try(ZipInputStream zip=new ZipInputStream(new BufferedInputStream(input))) {
            ZipEntry entry;byte[] buffer=new byte[65536];
            while((entry=zip.getNextEntry())!=null) {
                if(++entries>maxEntries)throw new IOException("ZIP exceeds "+maxEntries+" entries");
                boolean skip=entry.isDirectory()||ignored(entry.getName());File tmp=skip?null:File.createTempFile("import-", ".tmp",PhotoStore.directory(c));
                try {
                    long size=0;
                    try(OutputStream out=tmp==null?new OutputStream(){public void write(int b){}public void write(byte[] b,int off,int len){}}:new FileOutputStream(tmp)) {
                        int n;while((n=zip.read(buffer))!=-1) {
                            if(Thread.currentThread().isInterrupted())throw new InterruptedIOException("Import interrupted");
                            size+=n;total+=n;
                            // Account actual inflated bytes, even for directories or ignored metadata.
                            if(size>perEntry)throw new IOException("An entry exceeds the image limit");
                            if(total>totalLimit)throw new IOException("ZIP exceeds the unpacked size limit");
                            out.write(buffer,0,n);
                        }
                    }
                    zip.closeEntry(); // CRC must pass before publishing a photo into the album.
                    if(skip){if(!entry.isDirectory())result.skipped++;continue;}
                    try{PhotoStore.commit(c,tmp,extension(entry.getName()));result.added++;}
                    catch(IOException unsupported){result.skipped++;}
                } finally {if(tmp!=null)tmp.delete();}
            }
            if(entries==0)result.stopped="Empty or invalid ZIP";
        } catch(IOException failure) {result.stopped=failure.getMessage()==null?"Unreadable ZIP":failure.getMessage();}
        return result;
    }
}
