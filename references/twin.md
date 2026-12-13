# Your illustrated twin

The twin is an illustrated version of you that acts out situations ("I spent a week on this", "you
open the app and freeze"). It is optional. Without twin pictures the planner uses the dark stage.

## Make the pictures (any image tool you already use)

1. Take 3 to 5 photos of yourself: front, three-quarter, in the clothes you film in, plain light.
2. In your image tool, upload them and ask for one character sheet first:

   > A soft, painterly, semi-realistic digital illustration of the person in these photos, like a
   > frame from a high-end animated film: smooth painted shading, gentle skin texture, no hard
   > outlines, their real face shape, hair, beard and clothes. Front and three-quarter views on a
   > plain dark background.

3. Then make each scene from that sheet, one at a time, 16:9:

   > The same character from the sheet, seated at a wooden desk at night behind an open laptop,
   > looking at the camera with a small smile, lit from above by one warm spotlight cone, dust in
   > the light, a cool rim light down one edge, a soft blurred background with warm lamp bokeh,
   > near-black edges. Same painterly style as the sheet. Wide shot, 16:9.

   The twin still at the top of the README (`assets/run-3-twin.jpg`) is this kind of scene, made with
   an image tool from the host's own photos: one spotlight, one desk, dark edges.

4. For blinks: ask for the same picture with the eyes closed and nothing else changed. If the two
   do not line up within a pixel or two, skip the blink.

Check every picture against your real face. If it drifts (a different jawline, a different person),
make it again from the sheet. Never use another person's face.

## Where they go

```
JOB/twin/scene1.png          one picture per scene, 16:9 (1920x1080 or bigger)
JOB/twin/scene1_blink.png    optional: the same picture, eyes closed
JOB/twin/scene2.png
```

The planner uses the scenes in name order and loops them. In `JOB/settings.json`, `"twin"` is
`"off"`, `"some"` (about 15% of the first 3 minutes, the default) or `"lots"` (a twin-led opening).

## What the skill does with them

Each twin beat gets one slow camera move (a push on even beats, a pull on odd ones, half the move
done in the first quarter), a breathing spotlight that is warm by default and cold on lines about a
problem, dust that moves 12.5 times a second like hand animation, film grain, a heavy vignette, and
on every third twin beat a glass chat bar typing the line's key words.

## What it does not do

It does not animate arms, mouths or bodies. The pictures stay still and the camera, light, dust and
blinks move. For real acting, animate a few scenes with an image-to-video tool you already pay for,
save them as short mp4 files, and put them in the edit by hand. That costs money, so the skill never
does it for you.
