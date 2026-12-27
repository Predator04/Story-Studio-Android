"""Unlock original stories on a 2017 Teddy Ruxpin.

Teddy keeps his locked/unlocked list separately from the story files on the USB
drive. The files for stories 4-10 are already on the bear; only the list is
missing them. Sending each story's unlock code adds it back to the menu:
enter app mode (0x0C), unlock one story (0x11), leave app mode (0x0D).
This is the same sequence that enables custom slots 16-20. Nothing is read
from or written to the USB drive. See UNLOCKING.md for how it works.

Teddy needs a moment to store each unlock, so one story is unlocked per app
mode session and confirmed in the menu before the next. A menu of more than
eight books arrives in several radio packets and is reassembled here.

Needs Python 3.11 or newer and bleak:  pip install bleak
Usage: python unlock_originals.py [--ids 4,5,6] [--play 4] [--check] [--yes] [--selftest]
       Without --ids it covers the original stories sold as extras: 4-12, 14 and 15.
       When started without --check or --yes, it ends by offering to play a story.
"""
import asyncio,datetime,struct,sys
from pathlib import Path
from bleak import BleakClient,BleakScanner,BleakError
TX='a08d0002-ad34-43c8-a046-0744bad310f4'
RX='a08d0003-ad34-43c8-a046-0744bad310f4'
MENU,ENTER,UNLOCK,LEAVE,PLAY=0x01,0x0C,0x11,0x0D,0x03
LOG=Path('Unlock log.txt')
class CheckLater(Exception):pass
class NoMenu(Exception):pass
sent,tries,seen,settled=0,{},set(),False
def log(*parts):
 line=datetime.datetime.now().isoformat(timespec='seconds')+' '+' '.join(map(str,parts))
 print(line,flush=True)
 try:
  with LOG.open('a',encoding='utf8') as f:print(line,file=f)
 except OSError:pass
def remember(found):
 # Every reading must still contain every book from earlier readings.
 global seen
 lost=sorted(seen-set(found))
 seen|=set(found)
 if lost:raise RuntimeError('The menu is missing '+str(lost)+' compared with the earlier reading. Stop and run a check later.')
def frame(op,*args):
 b=bytes([1+len(args),op,*args])
 return b'\xaa'+b+bytes([-sum(b)%256])
def menu_ids(data):
 return [v[0] for v in struct.iter_unpack('>H',data)]
def selftest():
 # Codes published by the Teddy-Ruxuments project and replies logged from a real bear.
 assert frame(MENU,0)==bytes.fromhex('AA020100FD') and frame(ENTER,0)==bytes.fromhex('AA020C00F2') and frame(LEAVE,0)==bytes.fromhex('AA020D00F1')
 assert frame(UNLOCK,0,1)==bytes.fromhex('AA03110001EB') and frame(UNLOCK,0,4)==bytes.fromhex('AA03110004E8')
 assert frame(UNLOCK,0,12)==bytes.fromhex('AA0311000CE0') and frame(UNLOCK,0,16)==bytes.fromhex('AA03110010DC')
 assert frame(PLAY,0,4,0)==bytes.fromhex('AA0403000400F5')
 for story in range(1,21):assert sum(frame(UNLOCK,0,story)[1:])%256==0 and frame(UNLOCK,0,story)[3:5]==bytes([0,story])
 assert menu_ids(bytes.fromhex('00 01 00 02 00 03 00 10 00 11 00 12 00 13 00 14'))==[1,2,3,16,17,18,19,20]
 print('Packet and menu checks passed')
async def session(client,wanted,check_only,assume_yes,play=0,listen=False):
 global sent,settled
 q=asyncio.Queue();parts=[]
 def receive(_,v):
  nonlocal parts
  # A menu of more than eight books no longer fits one radio packet, so a reply arrives in
  # pieces. A status message can land between them, so pieces are kept per unfinished reply.
  if v[0]==170 or not parts:parts.append(bytearray(v))
  else:parts[0]+=v
  whole=[]
  for p in parts:
   while len(p)>=2 and p[0]==170 and len(p)>=p[1]+3:
    size=p[1]+3;whole.append(bytes(p[:size]));del p[:size]
   if p and p[0]!=170:p.clear()
  parts[:]=[p for p in parts if p]
  for m in whole:
   if not sum(m[1:])%256:q.put_nowait(m)
   else:log('Ignored a damaged message',m.hex(' ').upper())
 await client.start_notify(RX,receive)
 async def write(op,*args):
  nonlocal parts
  while not q.empty():q.get_nowait()
  parts=[]
  await client.write_gatt_char(TX,frame(op,*args),response=True)
 async def reply(op):
  try:
   while True:
    m=await asyncio.wait_for(q.get(),5)
    log('RX',m.hex(' ').upper())
    if m[2]==op+128:return m[3:-1]
  except TimeoutError:
   log('No reply to',hex(op))
   return None
 async def pause(seconds=.8):
  await asyncio.sleep(seconds)
  while not q.empty():log('RX',q.get_nowait().hex(' ').upper())
 async def playing():
  # Teddy announces a start (0x62), a resume (0x64) and each cue (0x61) while a story runs. Never unlock during a story.
  while not q.empty():q.get_nowait()
  await asyncio.sleep(10)
  heard=[]
  while not q.empty():heard.append(q.get_nowait())
  for m in heard:log('RX',m.hex(' ').upper())
  return any(m[2] in (0x61,0x62,0x64) for m in heard)
 async def menu():
  await write(MENU,0)
  data=await reply(MENU)
  if data is None or len(data)%2:raise NoMenu('Teddy did not list his books.')
  found=menu_ids(data)
  log('Teddy menu',found)
  remember(found)
  return found
 pending=lambda menu:[s for s in wanted if s not in menu]
 await pause(1)
 try:before=await menu()
 except NoMenu:
  # A run cut off before its last step can leave Teddy in app mode, where he ignores the menu.
  log('No menu reply. Leaving app mode and asking again...')
  await write(LEAVE,0)
  await pause()
  try:before=await menu()
  except NoMenu:raise CheckLater('Teddy did not list his books. Reconnecting to try once more.')
 if not {1,2,3}<=set(before) or any(s<1 or s>20 for s in before):raise RuntimeError('Unexpected menu. Nothing was changed.')
 if check_only:
  log('Still locked:',pending(before)) if pending(before) else log('Already unlocked:',wanted)
 else:
  locked=pending(before)
  if locked and await playing():raise RuntimeError('Teddy is playing a story. Let it finish, then run again. Nothing was changed.')
  if locked and not assume_yes:
   answer=await asyncio.to_thread(input,'Unlock stories '+', '.join(map(str,locked))+' on Teddy? This adds them to his menu. (y/n) ')
   if answer.strip().lower()!='y':log('Cancelled. Nothing was changed.');locked=[]
  while locked:
   todo=[s for s in locked if tries.get(s,0)<2]
   if not todo:
    log('Still locked after two attempts:',locked,'Turn Teddy off for a minute, turn him on, then run again.');break
   for story in todo:
    await pause()
    await write(ENTER,0)
    if await reply(ENTER)!=b'\0':raise RuntimeError('Teddy did not confirm app mode. Nothing more was changed.')
    try:
     await pause()
     tries[story]=tries.get(story,0)+1;sent+=1
     await write(UNLOCK,0,story)
     answer=await reply(UNLOCK)
     log('Unlock story',story,'reply','none' if answer is None else answer.hex(' ').upper())
     await pause(1.5)
    finally:
     try:
      await write(LEAVE,0)
      await pause()
     except Exception as e:log('Could not leave app mode:',repr(e),'Reconnecting ends app mode too.')
    # Teddy has not answered right after a registration before. Read only; reconnect rather than repeat.
    try:before=await menu()
    except NoMenu:raise CheckLater('Teddy did not answer after unlocking story '+str(story)+'. Reconnecting to read the menu.')
    log('Story',story,'is in the menu.' if story in before else 'is not listed yet.')
   locked=pending(before)
  left=pending(before)
  log('Still locked:',left) if left else log('All requested stories are unlocked:',wanted)
 async def start(story):
  if story not in before:log('Story',story,'is not in the menu, so it was not started.')
  else:
   await pause()
   await write(PLAY,0,story,0)
   answer=await reply(PLAY)
   log('Start story',story,'reply','none' if answer is None else answer.hex().upper(),'(00 accepted, FF declined). Listen to Teddy.')
 if play:await start(play)
 if listen:
  # Started with a double-click, the owner types a story number to hear it before the window closes.
  while True:
   answer=(await asyncio.to_thread(input,'Type a story number to hear it on Teddy, or press Enter to finish. ')).strip()
   if not answer:break
   if not answer.isdigit() or not 1<=int(answer)<=20:log('Type a story number from 1 to 20.');continue
   await start(int(answer))
   await pause(2)
  settled=True
 return before
async def main(wanted,check_only,assume_yes,play=0,listen=False):
 devices=[]
 end=asyncio.get_running_loop().time()+45
 while asyncio.get_running_loop().time()<end:
  devices=[d for d in await BleakScanner.discover(timeout=5) if (d.name or '').lower().replace(' ','').startswith('teddyruxpin')]
  if devices:break
  log('Still looking for Teddy...')
 if len(devices)!=1:
  raise RuntimeError('Expected one Teddy with a flashing green Bluetooth light. Unplug USB, turn Teddy on, press the Bluetooth button on his back, and close any other app connected to him.')
 log('Found',devices[0].name,devices[0].address)
 sent_before,quiet=0,0
 # Reconnects are fine while unlocks keep being sent. Two silent attempts in a row end the run.
 for attempt in range(12):
  try:
   async with BleakClient(devices[0],timeout=15) as client:return await session(client,wanted,check_only,assume_yes,play,listen)
  except CheckLater as e:log(e)
  except (TimeoutError,BleakError) as e:
   log('Could not talk to Teddy:',repr(e))
  quiet=0 if sent>sent_before else quiet+1
  sent_before=sent
  if quiet>=2:break
  log('Reconnecting...')
  await asyncio.sleep(2)
 raise RuntimeError('Teddy did not answer. Turn him off and on, press the Bluetooth button on his back, close any other app connected to him, then run again.')
def teddy_on_usb():
 # While he is on USB, Teddy shows a drive with his Books folder and his Bluetooth is off.
 for i in range(26):
  drive=Path(chr(65+i)+':/')
  if (drive/'Books/Intro.bin').is_file() and (drive/'Books/Story01.bin').is_file():return drive
 return None

if __name__=='__main__':
 args=sys.argv[1:]
 if '--selftest' in args:selftest();sys.exit()
 # The original stories sold as extras: 4-12, 14 and 15. There is no story 13.
 wanted=[4,5,6,7,8,9,10,11,12,14,15]
 play=0
 for i,a in enumerate(args):
  if a=='--ids':wanted=[int(x) for x in args[i+1].split(',')]
  if a=='--play':play=int(args[i+1])
 if any(s<1 or s>20 for s in wanted) or len(set(wanted))!=len(wanted):sys.exit('Choose story numbers from 1 to 20.')
 if not 0<=play<=20:sys.exit('Choose a story to play from 1 to 20.')
 check_only,assume_yes='--check' in args,'--yes' in args
 listen=not check_only and not assume_yes and sys.stdin is not None and sys.stdin.isatty()
 try:
  if not check_only and not assume_yes:
   drive=teddy_on_usb()
   if drive:print(f'Teddy is still plugged in by USB, as {drive}. Unplug him first: his Bluetooth is off while he is on USB.')
   print('1  Turn Teddy on, then press the Bluetooth button on his back. Wait for the flashing green light.')
   print('2  Close any other app that is connected to Teddy, and let any story he is telling finish.')
   input('Press Enter to check Teddy\'s menu. ')
  asyncio.run(main(wanted,check_only,assume_yes,play,listen))
 except KeyboardInterrupt:log('Cancelled.')
 except Exception as e:log('Stopped.',str(e) or repr(e));sys.exit(1)
 finally:
  # Started with a double-click, the window would close before the result can be read.
  # After the offer to play a story, the owner has already said to finish.
  if listen and not settled:input('Press Enter to close. ')
