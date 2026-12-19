package local.monochrome.widget;

import android.app.*;
import android.appwidget.AppWidgetManager;
import android.content.*;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.*;
import android.view.View;
import android.widget.*;
import java.io.*;
import java.util.*;

public class PhotoSettingsActivity extends Activity {
    private static final int PICK=20,EXPORT=21,IMPORT_ZIP=22;
    private LinearLayout content, album; private ImageView preview; private TextView status;
    private EditText minutes; private int previewGeneration, albumGeneration, albumPage;
    private final List<View> controls=new ArrayList<>();
    private Operation operation;
    private static class Operation {volatile boolean busy; volatile String message=""; volatile Runnable listener;}
    @Override public Object onRetainNonConfigurationInstance() {return operation;}
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);setResult(RESULT_CANCELED);
        operation=(Operation)getLastNonConfigurationInstance(); if(operation==null) operation=new Operation();
        LinearLayout outer=PhotoUi.root(this);ScrollView scroll=new ScrollView(this);outer.addView(scroll);
        content=new LinearLayout(this);content.setOrientation(1);scroll.addView(content);
        PhotoUi.text(this,content,"Your moments",30);
        PhotoUi.text(this,content,"A shared photo album for your Photos widgets. Shape, monochrome and timing apply to all of them.",14);
        preview=new ImageView(this);preview.setScaleType(ImageView.ScaleType.FIT_CENTER);preview.setContentDescription("Widget shape and monochrome preview");
        content.addView(preview,new LinearLayout.LayoutParams(-1,PhotoUi.dp(this,230)));
        addButton("Add photos",v -> {Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("image/*").addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_ALLOW_MULTIPLE,true);launch(i,PICK);});
        addButton("Import photos from ZIP",v -> launch(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"application/zip","application/x-zip-compressed","application/octet-stream"}).addCategory(Intent.CATEGORY_OPENABLE),IMPORT_ZIP));
        addButton("Save all originals as ZIP",v -> launch(new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/zip").addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_TITLE,"LetWidgets-photos.zip"),EXPORT));
        PhotoUi.text(this,content,"Shape",18);
        ShapePicker shape=new ShapePicker(this,PhotoRenderer.SHAPES,PhotoStore.prefs(this).getString("shape","Rounded"),name -> {
            PhotoStore.prefs(this).edit().putString("shape",name).apply();updatePreview();PhotoWidget.refresh(this);
        });
        content.addView(shape);controls.add(shape);
        Switch mono=new Switch(this);mono.setText("Black & white widget");mono.setTextSize(17);mono.setMinHeight(PhotoUi.dp(this,56));mono.setChecked(PhotoStore.prefs(this).getBoolean("mono",true));content.addView(mono);controls.add(mono);
        mono.setOnCheckedChangeListener((b,checked) -> {PhotoStore.prefs(this).edit().putBoolean("mono",checked).apply();updatePreview();PhotoWidget.refresh(this);});
        PhotoUi.text(this,content,"Change photo every…",18);
        minutes=new EditText(this);minutes.setInputType(android.text.InputType.TYPE_CLASS_NUMBER);minutes.setSingleLine(true);minutes.setHint("Minutes · 0 = manual");minutes.setText(String.valueOf(PhotoStore.prefs(this).getLong("interval",3600000L)/60000));content.addView(minutes);controls.add(minutes);
        addButton("Save interval",v -> {
            try {int value=Integer.parseInt(minutes.getText().toString());if(value!=0&&(value<15||value>10080)) throw new NumberFormatException();
                SharedPreferences.Editor edit=PhotoStore.prefs(this).edit().putLong("interval",PhotoRotation.interval(value));
                for(int id:PhotoWidget.ids(this)) edit.putLong("last_"+id,System.currentTimeMillis());edit.apply();PhotoWidget.refresh(this);Toast.makeText(this,"Interval saved",Toast.LENGTH_SHORT).show();
            } catch(NumberFormatException e) {minutes.setError("Use 0 for manual, or 15–10080 minutes");}
        });
        PhotoUi.text(this,content,"Android may delay automatic changes to save battery. Tap the left quarter for the previous photo, the right quarter for the next, or the middle half to open it. These touch zones are completely invisible. Settings are available only in the app. Horizontal swipes are reserved by the launcher; swipe inside the full-screen photo instead.",14);
        int widgetId=getIntent().getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,AppWidgetManager.INVALID_APPWIDGET_ID);
        addButton(widgetId<0?"Add Photos widget":"Done",v -> {
            if(widgetId>=0) {PhotoWidget.refresh(this);setResult(RESULT_OK,new Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,widgetId));finish();}
            else {AppWidgetManager m=AppWidgetManager.getInstance(this);if(m.isRequestPinAppWidgetSupported()) m.requestPinAppWidget(new ComponentName(this,PhotoWidget.class),null,null);else Toast.makeText(this,"Long-press home → Widgets → LetWidgets",Toast.LENGTH_LONG).show();}
        });
        status=PhotoUi.text(this,content,"",14);album=new LinearLayout(this);album.setOrientation(1);content.addView(album);
        PhotoUi.text(this,content,"Selected images are copied into private storage (up to 100 MB each). ZIP import appends to this album, including photos in folders. Non-images are skipped; up to 100 MB per entry, 512 MB unpacked and 1000 entries per archive. If import stops, successfully added photos remain. Originals stay unchanged. ZIP includes original files, without the widget's crop or filter. Removing a copy here never deletes it from your gallery.",13);
        reload();
    }
    private void addButton(String text,View.OnClickListener listener) {controls.add(PhotoUi.button(this,content,text,listener));}
    private void launch(Intent intent,int code) {try {startActivityForResult(intent,code);} catch(ActivityNotFoundException e) {Toast.makeText(this,"No document picker is available",Toast.LENGTH_LONG).show();}}
    @Override public void onResume() {super.onResume();operation.listener=() -> {if(!isDestroyed()) reload();};reload();}
    @Override public void onPause() {operation.listener=null;super.onPause();}
    private void reload() {
        if(album==null)return;
        for(View control:controls) control.setEnabled(!operation.busy);
        status.setText(operation.busy?"Working… Please keep the app open.":operation.message);
        album.removeAllViews();List<File> files=PhotoStore.files(this);PhotoUi.text(this,album,"Album · "+files.size()+" photos",20);
        int albumRequest=++albumGeneration;
        albumPage=Math.min(albumPage,Math.max(0,(files.size()-1)/20));
        for(int i=albumPage*20;i<Math.min(files.size(),(albumPage+1)*20);i++) {
            final File file=files.get(i);LinearLayout row=new LinearLayout(this);row.setGravity(android.view.Gravity.CENTER_VERTICAL);album.addView(row);
            ImageView thumb=new ImageView(this);thumb.setScaleType(ImageView.ScaleType.CENTER_CROP);thumb.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);row.addView(thumb,new LinearLayout.LayoutParams(PhotoUi.dp(this,56),PhotoUi.dp(this,56)));
            PhotoRenderer.PREVIEWS.execute(() -> {if(albumRequest!=albumGeneration)return;try {Bitmap b=PhotoRenderer.decode(file,160);runOnUiThread(() -> {if(!isDestroyed()&&albumRequest==albumGeneration)thumb.setImageBitmap(b);else b.recycle();});}catch(Exception | OutOfMemoryError ignored){}});
            Button open=PhotoUi.button(this,row,"Photo "+(i+1),v -> startActivity(new Intent(this,PhotoViewerActivity.class).putExtra("photo",file.getName())));open.setEnabled(!operation.busy);
            Button remove=PhotoUi.button(this,row,"Remove",v -> new AlertDialog.Builder(this).setTitle("Remove this photo?").setMessage("Only the private album copy is removed. Your gallery original is kept.").setNegativeButton("Cancel",null).setPositiveButton("Remove",(d,w) -> work(() -> {synchronized(PhotoStore.LOCK){if(!file.delete()) throw new IOException("Could not remove photo");}return "Photo removed";})).show());remove.setEnabled(!operation.busy);
        }
        if(files.size()>20) {
            LinearLayout pages=new LinearLayout(this);album.addView(pages);
            Button before=PhotoUi.button(this,pages,"‹ Album page",v -> {albumPage--;reload();});before.setEnabled(!operation.busy&&albumPage>0);
            Button after=PhotoUi.button(this,pages,"Album page ›",v -> {albumPage++;reload();});after.setEnabled(!operation.busy&&(albumPage+1)*20<files.size());
        }
        updatePreview();
    }
    private void updatePreview() {
        if(preview==null)return;int request=++previewGeneration;
        List<File> files=PhotoStore.files(this);if(files.isEmpty()) {preview.setImageDrawable(null);preview.setBackgroundResource(R.drawable.widget_bg);return;}
        preview.setBackgroundColor(android.graphics.Color.TRANSPARENT);
        String shape=PhotoStore.prefs(this).getString("shape","Rounded");boolean mono=PhotoStore.prefs(this).getBoolean("mono",true);
        PhotoRenderer.PREVIEWS.execute(() -> {if(request!=previewGeneration)return;try {Bitmap b=PhotoRenderer.render(files.get(0),560,460,shape,mono);runOnUiThread(() -> {if(!isDestroyed()&&request==previewGeneration)preview.setImageBitmap(b);else b.recycle();});} catch(Exception | OutOfMemoryError ignored) {runOnUiThread(() -> {if(!isDestroyed()&&request==previewGeneration)preview.setImageDrawable(null);});}});
    }
    private interface Task {String run() throws Exception;}
    private void work(Task task) {
        if(operation.busy)return;Operation op=operation;op.busy=true;reload();Context app=getApplicationContext();
        PhotoStore.IO.execute(() -> {try {op.message=task.run();}catch(Exception e){op.message="Could not complete: "+e.getMessage();}finally{op.busy=false;PhotoWidget.refresh(app);new Handler(Looper.getMainLooper()).post(() -> {if(op.listener!=null)op.listener.run();});}});
    }
    @Override public void onActivityResult(int request,int result,Intent data) {
        super.onActivityResult(request,result,data);if(result!=RESULT_OK||data==null)return;
        Context app=getApplicationContext();
        if(request==PICK) {
            Set<Uri> uris=new LinkedHashSet<>();if(data.getClipData()!=null) for(int i=0;i<data.getClipData().getItemCount();i++)uris.add(data.getClipData().getItemAt(i).getUri());else if(data.getData()!=null)uris.add(data.getData());
            work(() -> {int ok=0,failed=0;for(Uri uri:uris)try{PhotoStore.add(app,uri);ok++;}catch(IOException|RuntimeException e){failed++;}return ok+" photos added"+(failed>0?" · "+failed+" could not be imported (unsupported, too large or unavailable)":"");});
        } else if(request==IMPORT_ZIP && data.getData()!=null) {Uri uri=data.getData();work(() -> PhotoArchive.importZip(app,uri).message());
        } else if(request==EXPORT && data.getData()!=null) {Uri uri=data.getData();work(() -> {PhotoStore.export(app,uri);return "ZIP saved with all originals";});}
    }
}
