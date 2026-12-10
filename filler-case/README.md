# Filler blindness: real case from Germany (standalone reel)

A separate reel in the reference reel's style: you on camera with KA + EN captions and labels,
cut with three full-screen case cards using the pictures from the reference. No old footage.

## Script to read on camera

The doctor's own text (2026-12-10). Pause for a breath between lines; the pauses are cut out.
During **CARD** lines your voice plays over the full-screen card.

### ON CAMERA: hook
1. **სიბრმავე, რომელიც გლაბელას ზონაში ფილერის ინექციის შემდეგ განვითარდა.**  
   _Blindness that developed after a filler injection in the glabella._

### CARD: case
2. **0.7 მლ ფილერის შეყვანის შემდეგ პაციენტს მალევე დაეწყო ცვლილებები მხედველობაზე და მარცხენა თვალის ფუნქციაზე.**  
   _Soon after 0.7 ml of filler, the patient's vision and left-eye function began to change._

### CARD: day2
3. **მსგავსი ნიშნების გამოჩენისთანავე დერმატოლოგმა დაიწყო ჰიალურონიდაზას გამოყენება, ხოლო ოფთალმოლოგის მიერ დაინიშნა სტეროიდებით მკურნალობა.**  
   _As soon as these signs appeared, a dermatologist started hyaluronidase and an ophthalmologist prescribed steroids._

### CARD: mri
4. **2.5 თვის შემდეგ პაციენტს მაინც აღენიშნება ცვლილებები მხედველობაზე.**  
   _Two and a half months later, her vision is still affected._

### ON CAMERA: lesson
5. **მსგავს სახიფათო ზონებში ფილერის ინექციებზე უკვე ბევრი ექიმი საუბრობს, რომლებიც განსაკუთრებულ გართულებებად იქცევა.**  
   _Many doctors already talk about filler injections in danger zones like this, because of the serious complications they can cause._
6. **არ აქვს მნიშვნელობა, კანულას გამოიყენებთ თუ ნემსს, მსგავსი გართულებების შანსი მაინც არსებობს.**  
   _Cannula or needle, the risk of such complications is still there._
7. **ამიტომაც უმნიშვნელოვანესია, დროულად მოხდეს პირველადი დახმარების გაწევა და სწორი პროტოკოლით მკურნალობა.**  
   _That's why early first aid and treatment with the right protocol matter most._

## Source

Davidova P, Müller M, Wenner Y, König C, Kenikstul N, Kohnen T. Ophthalmic artery occlusion after
glabellar hyaluronic acid filler injection. Am J Ophthalmol Case Rep. 2022;26:101407.
doi:10.1016/j.ajoc.2022.101407. Licence CC BY-NC-ND 4.0: keep the credit on the cards.

Facts checked against the full text: 43-year-old woman, first filler, 0.7 mL Restylane in the glabella
by a non-medical practitioner; vision darkened during the injection; the area was massaged and she
reached hospital 1 h later; at 2.5 months the lids had recovered, the left eye stayed blind.

## Files

- `reference_transcript.md`: what the doctor in the reference reel says (EN + KA)
- `content.py`: script, card text, labels (edit wording here)
- `photos.py <reference.mp4> photos/`: lifts the 3 pictures from the reference reel
- `gfx.py`: card and label graphics
- `build.py <base.mov> <timing.json> <work> <out.mp4>`: final assembly from your recording
- `preview.py <work> <out.mp4>`: silent layout preview, grey placeholder where you will be on camera
