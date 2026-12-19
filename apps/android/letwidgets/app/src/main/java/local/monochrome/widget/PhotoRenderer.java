package local.monochrome.widget;

import android.graphics.*;
import android.media.ExifInterface;
import android.os.Build;
import java.io.*;

final class PhotoRenderer {
    static final java.util.concurrent.ExecutorService PREVIEWS = java.util.concurrent.Executors.newSingleThreadExecutor();
    static final String[] SHAPES = {"Rounded", "Circle", "Capsule", "Arch", "Pebble", "Flower", "Soft star", "Bloom", "Scallop", "Clover"};
    static Bitmap decode(File file, int edge) throws IOException {
        if (Build.VERSION.SDK_INT >= 28) {
            return ImageDecoder.decodeBitmap(ImageDecoder.createSource(file), (decoder, info, source) -> {
                int w = info.getSize().getWidth(), h = info.getSize().getHeight();
                float scale = Math.min(1f, edge / (float)Math.max(w,h));
                decoder.setTargetSize(Math.max(1,(int)(w*scale)), Math.max(1,(int)(h*scale)));
                decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
            });
        }
        BitmapFactory.Options o = new BitmapFactory.Options(); o.inJustDecodeBounds=true;
        BitmapFactory.decodeFile(file.toString(),o);
        o.inSampleSize=1; while (Math.max(o.outWidth,o.outHeight)/o.inSampleSize > edge*2) o.inSampleSize*=2;
        o.inJustDecodeBounds=false;
        Bitmap b=BitmapFactory.decodeFile(file.toString(),o);
        if (b == null) throw new IOException("Cannot decode image");
        int orientation = new ExifInterface(file.toString()).getAttributeInt(ExifInterface.TAG_ORIENTATION, 1);
        Matrix m=new Matrix();
        switch(orientation) {
            case 2: m.setScale(-1,1); break; case 3: m.setRotate(180); break;
            case 4: m.setScale(1,-1); break; case 5: m.setRotate(90); m.postScale(-1,1); break;
            case 6: m.setRotate(90); break; case 7: m.setRotate(-90); m.postScale(-1,1); break;
            case 8: m.setRotate(-90); break;
        }
        Bitmap rotated=Bitmap.createBitmap(b,0,0,b.getWidth(),b.getHeight(),m,true);
        if(rotated!=b) b.recycle(); return rotated;
    }
    static Bitmap render(File file, int width, int height, String shape, boolean mono) throws IOException {
        Bitmap source=decode(file,1200);
        Bitmap result=Bitmap.createBitmap(width,height,Bitmap.Config.ARGB_8888);
        Canvas canvas=new Canvas(result); Path path=new Path();
        float w=width,h=height;
        if (MaterialShape.decorative(shape)) {
            float[] points=MaterialShape.points(shape,width,height,true);
            path.moveTo(points[0],points[1]);
            for(int i=2;i<points.length;i+=2) path.lineTo(points[i],points[i+1]);
            path.close();
        } else if ("Circle".equals(shape)) {
            path.addCircle(w/2,h/2,Math.min(w,h)/2,Path.Direction.CW);
        } else if ("Arch".equals(shape)) path.addRoundRect(new RectF(0,0,w,h),new float[]{w/2,w/2,w/2,w/2,24,24,24,24},Path.Direction.CW);
        else if ("Pebble".equals(shape)) path.addRoundRect(new RectF(0,0,w,h),new float[]{w*.42f,h*.42f,w*.16f,h*.16f,w*.42f,h*.42f,w*.16f,h*.16f},Path.Direction.CW);
        else {float radius=Math.min(w,h)*("Capsule".equals(shape)?.5f:.13f);path.addRoundRect(new RectF(0,0,w,h),radius,radius,Path.Direction.CW);}
        BitmapShader shader=new BitmapShader(source,Shader.TileMode.CLAMP,Shader.TileMode.CLAMP);
        float scale=Math.max(w/source.getWidth(),h/source.getHeight());
        Matrix matrix=new Matrix(); matrix.setScale(scale,scale); matrix.postTranslate((w-source.getWidth()*scale)/2,(h-source.getHeight()*scale)/2);
        shader.setLocalMatrix(matrix); Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG); paint.setShader(shader);
        if(mono) { ColorMatrix cm=new ColorMatrix(); cm.setSaturation(0); paint.setColorFilter(new ColorMatrixColorFilter(cm)); }
        canvas.drawPath(path,paint); source.recycle(); return result;
    }
}
