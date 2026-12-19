package local.monochrome.widget;

import android.app.Activity;
import android.graphics.Bitmap;
import android.os.Bundle;
import android.view.*;
import android.widget.*;
import java.io.File;
import java.util.List;

/** A dedicated photo destination: tapping the widget never visits the dashboard. */
public class PhotoViewerActivity extends Activity {
    private List<File> files; private int index, generation; private ImageView image; private TextView title; private float downX,downY;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state); files=PhotoStore.files(this);
        String name=state==null?getIntent().getStringExtra("photo"):state.getString("photo");
        for(int i=0;i<files.size();i++) if(files.get(i).getName().equals(name)) index=i;
        LinearLayout root=PhotoUi.root(this);
        Button close=PhotoUi.button(this,root,"Close photo",v -> finish());
        title=PhotoUi.text(this,root,"",14);
        image=new ImageView(this); image.setScaleType(ImageView.ScaleType.FIT_CENTER); image.setContentDescription("Original photo. Swipe left or right to browse.");
        root.addView(image,new LinearLayout.LayoutParams(-1,0,1));
        image.setOnTouchListener((v,event) -> {
            if(event.getAction()==MotionEvent.ACTION_DOWN) {downX=event.getX();downY=event.getY();return true;}
            if(event.getAction()==MotionEvent.ACTION_UP) {float dx=event.getX()-downX,dy=event.getY()-downY;
                if(Math.abs(dx)>PhotoUi.dp(this,48)&&Math.abs(dx)>Math.abs(dy)) change(dx<0?1:-1); else v.performClick(); return true;}
            return true;
        });
        LinearLayout buttons=new LinearLayout(this); root.addView(buttons);
        PhotoUi.button(this,buttons,"‹ Previous",v -> change(-1)); PhotoUi.button(this,buttons,"Next ›",v -> change(1)); show();
    }
    private void change(int step) {index=PhotoRotation.index(index,step,files.size());show();}
    private void show() {
        int request=++generation;
        if(files.isEmpty()) {title.setText("No photos in this album");return;}
        File file=files.get(index); title.setText((index+1)+" / "+files.size()+" · Original"); image.setImageDrawable(null);
        PhotoRenderer.PREVIEWS.execute(() -> {
            try {Bitmap bitmap=PhotoRenderer.decode(file,2048); runOnUiThread(() -> {if(!isDestroyed()&&request==generation) image.setImageBitmap(bitmap); else bitmap.recycle();});}
            catch(Exception | OutOfMemoryError e) {runOnUiThread(() -> {if(!isDestroyed()&&request==generation) title.setText("Photo is unavailable");});}
        });
    }
    @Override public void onSaveInstanceState(Bundle out) {super.onSaveInstanceState(out);if(!files.isEmpty()) out.putString("photo",files.get(index).getName());}
}
