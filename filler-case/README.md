# Filler blindness: real case from Germany (standalone reel)

A separate reel in the reference reel's style: you on camera with KA + EN captions and labels,
cut with three full-screen case cards using the pictures from the reference. No old footage.

## Script to read on camera

Pause for a breath between lines; the pauses are cut out in the edit.
During **CARD** lines your voice plays over the full-screen card.

### ON CAMERA: hook
1. **ფილერმა გლაბელაში შეიძლება სიბრმავე გამოიწვიოს.**  
   _Filler in the glabella can cause blindness._
2. **აი, როგორ ხდება ეს რეალურად.**  
   _Here's how it really happens._

### CARD: case
3. **გერმანია. 43 წლის ქალი, პირველი ფილერი გლაბელაში.**  
   _Germany. A 43-year-old woman, her first filler in the glabella._
4. **სულ 0.7 მილილიტრი, და არა ექიმის მიერ.**  
   _Just 0.7 ml, and not done by a doctor._
5. **ინექციის დროსვე მარცხენა თვალში დაუბნელდა.**  
   _During the injection, her left eye went dark._

### ON CAMERA: hour
6. **ინექტორმა ზონა მოზილა და დაელოდა.**  
   _The injector massaged the area and waited._
7. **საავადმყოფოში ის მხოლოდ ერთი საათის შემდეგ მივიდა.**  
   _She reached the hospital only an hour later._

### CARD: day2
8. **ორი დღის შემდეგ: შუბლზე და ცხვირზე წითელი, შეშუპებული, ჩალურჯებული კანი,**  
   _Two days later: red, swollen, bruised skin on the forehead and nose,_
9. **დაწეული ქუთუთო, და თვალი საერთოდ არ მოძრაობს.**  
   _a drooping eyelid, and an eye that can't move at all._

### CARD: mri
10. **ფილერმა დახშო თვალის არტერია, რომელიც კვებავს ბადურას, თვალის კუნთებს და ქუთუთოებს.**  
   _The filler blocked the ophthalmic artery, which feeds the retina, the eye muscles and the lids._
11. **ქუთუთოები ორნახევარ თვეში აღდგა. მხედველობა — არა.**  
   _The lids recovered within two and a half months. Her sight did not._

### ON CAMERA: ask
12. **ამიტომ ყოველთვის ჰკითხეთ: ვინ გიკეთებთ ინექციას,**  
   _So always ask: who is injecting you,_
13. **იცის თუ არა ანატომია, და აქვს თუ არა ხელთ ჰიალურონიდაზა.**  
   _do they know the anatomy, and do they have hyaluronidase on hand._
14. **თვალის შემთხვევაში დრო წუთებით ითვლება.**  
   _When it's the eye, time is counted in minutes._

### ON CAMERA: cta
15. **შეინახეთ და გაუზიარეთ მას, ვინც ფილერს აპირებს.**  
   _Save this and share it with someone planning filler._

## Source

Davidova P, Müller M, Wenner Y, König C, Kenikstul N, Kohnen T. Ophthalmic artery occlusion after
glabellar hyaluronic acid filler injection. Am J Ophthalmol Case Rep. 2022;26:101407.
doi:10.1016/j.ajoc.2022.101407. Licence CC BY-NC-ND 4.0: keep the credit on the cards.

Facts checked against the full text: 43-year-old woman, first filler, 0.7 mL Restylane in the glabella
by a non-medical practitioner; vision darkened during the injection; the area was massaged and she
reached hospital 1 h later; at 2.5 months the lids had recovered, the left eye stayed blind.

## Files

- `content.py`: script, card text, labels (edit wording here)
- `photos.py <reference.mp4> photos/`: lifts the 3 pictures from the reference reel
- `gfx.py`: card and label graphics
- `build.py <base.mov> <timing.json> <work> <out.mp4>`: final assembly from your recording
- `preview.py <work> <out.mp4>`: silent layout preview, grey placeholder where you will be on camera
