// The story state (a port of UNSStory, NSStory.cpp): objective stage, inventory, gear, mail, photos, the Underground
// feed, and the fields stealth jobs write for the HUD. One Story lives for the whole session and carries between
// buildings (the plant, the bank). Toast colours are Unreal linear colours [r, g, b]; the HUD converts them.
import { audio } from './core.js';

export const Stage = { CheckLaptop: 0, RockPaper: 1, GrabMop: 2, CleanMess: 3, BackToCloset: 4, FindCamera: 5, CraftCamera: 6, EquipCamera: 7, PhotoBoss: 8, PostIt: 9, Done: 10 };
export const Tool = { None: 'None', Mop: 'Mop', Polaroid: 'Polaroid', MopDriver: 'MopDriver', TapeLight: 'TapeLight' };

const ITEM_NAMES = {
  DuctTape: 'Duct Tape', BustedPolaroid: 'Busted Polaroid', Foil: 'Tinfoil', Mop: 'Mop', Polaroid: 'Polaroid Camera',
  TinfoilHat: 'Tinfoil Hat', Keycard: 'Keycard', Screwdriver: 'Screwdriver', Flashlight: 'Flashlight', Memo: 'Crumpled Memo',
  MopDriver: 'Mop-Driver', TapeLight: 'Tape Light',
};
const TOOL_NAMES = { Mop: 'Mop', MopDriver: 'Mop-Driver', Polaroid: 'Polaroid', TapeLight: 'Tape Light', None: 'Empty hands' };
const YELLOW = [1, 0.85, 0.3], GREEN = [0.7, 1, 0.6], BLUE = [0.6, 0.9, 1];

export class Story {
  constructor(G) {
    this.G = G;
    this.stage = Stage.CheckLaptop;
    this.messTotal = 3; this.messCleaned = 0;
    this.toasts = []; this.pauseToasts = false;
    this.items = {};
    this.owned = new Set();
    this.equipped = Tool.None;
    this.inbox = [];
    this.photos = [];      // { url, alien, posted, caption }
    this.posts = [];       // { photo, caption, age, likes }
    this.followers = 0; this.followerAccum = 0;
    this.flashT = 0; this.showPhoto = -1; this.showPhotoT = 0;
    this.gusGone = false;
    this.doneT = 0; this.travelled = false; this.endSeen = false;
    // stealth jobs (the mission writes these every frame for the HUD)
    this.missionObjective = ''; this.detect = 0; this.trespass = false; this.hiddenNow = false; this.caughtNow = false;
    this.blackout = 0; this.travelBlack = 0;
    this.endTitle = ''; this.endLine = ''; this.endT = -1;
    this.changed = 1;      // bumped whenever the laptop should redraw
    this.recipes = [
      { out: 'Polaroid', tool: Tool.Polaroid, in: ['BustedPolaroid', 'DuctTape'], blurb: 'Tape the cracked case shut. The lens still works... and it sees more than it should.', needTool: Tool.None, replaces: false },
      { out: 'MopDriver', tool: Tool.MopDriver, in: ['Screwdriver', 'DuctTape'], blurb: 'Tape the screwdriver to the end of your mop. Reaches screws way up high. Still mops.', needTool: Tool.Mop, replaces: true },
      { out: 'TapeLight', tool: Tool.TapeLight, in: ['Flashlight', 'DuctTape'], blurb: 'Hold it to see, or stick it on any wall or floor. Light where you want it... and people come see who left it.', needTool: Tool.None, replaces: false },
      { out: 'TinfoilHat', tool: Tool.None, in: ['Foil', 'DuctTape'], blurb: 'Blocks the broadcast. Probably. Looks great either way.', needTool: Tool.None, replaces: false },
    ];
    this.mail('Mr. Plimpton (Floor Supervisor)', 'URGENT: mess on Line 3',
      'Custodians,\n\nOne of the product got loose on the kill floor and made a mess by the Grinder. ' +
      'One of you clean it up. The other, walk the product back to its pen. ' +
      'The executives are touring the floor tonight. Smile.\n\nThe product is happy. You are happy. We are all happy here.\n\n' +
      '- Mr. Plimpton\nHappy Acres Meat Co.');
  }

  static itemName(id) { return ITEM_NAMES[id] || id; }
  static toolName(t) { return TOOL_NAMES[t] || 'Empty hands'; }
  static captions(alien) {
    return alien
      ? ['THIS is who signs our paychecks.', 'Look closer at Happy Acres.', 'The product is NOT happy. Neither am I.']
      : ['Another beautiful night at the plant.', 'Something smells wrong here (besides the cows).', 'Does anyone else work night shift?'];
  }

  tick(dt) {
    if (!this.pauseToasts) for (let i = this.toasts.length - 1; i >= 0; i--) { this.toasts[i].time -= dt; if (this.toasts[i].time <= 0) this.toasts.splice(i, 1); }
    this.flashT = Math.max(0, this.flashT - dt);
    if (this.showPhotoT > 0) { this.showPhotoT -= dt; if (this.showPhotoT <= 0) this.showPhoto = -1; }
    // the underground grows while there are posts out there
    for (const p of this.posts) {
      p.age += dt;
      const rate = this.photos[p.photo] && this.photos[p.photo].alien ? 2.2 : 0.3;
      if (Math.random() < rate * dt * 2) p.likes++;
      this.followerAccum += rate * dt * Math.max(0.2, 1.5 - p.age / 60);
    }
    while (this.followerAccum >= 1) { this.followerAccum -= 1; this.followers++; }
    if (this.stage === Stage.Done && !this.endSeen) {
      this.doneT += dt;
      // night one's over: on to night two, the bank
      if (this.doneT > 13 && !this.travelled && this.G && this.G.hasLevel('bank')) {
        this.travelled = true;
        this.G.travel('bank');
      }
    }
    if (this.endT >= 0) this.endT += dt;
  }

  setStage(s) {
    if (s === this.stage) return;
    this.stage = s;
    this.changed++;
    switch (s) {
      case Stage.RockPaper: this.toast('Talk to Gus: who mops?', YELLOW); break;
      case Stage.GrabMop: this.toast('New objective: grab your mop', YELLOW); break;
      case Stage.CleanMess: this.toast('Find the mess by the Grinder', YELLOW); break;
      // (the Underground's call up the drains says it: no toast, no mail)
      case Stage.BackToCloset: break;
      case Stage.FindCamera: this.toast('Find what they left behind the toilet (restroom, end stall)', YELLOW); break;
      case Stage.CraftCamera: this.toast('Tape it back together (laptop: Craft)', YELLOW); break;
      case Stage.EquipCamera: this.toast('Equip the Polaroid on your laptop (Gear)', YELLOW); break;
      case Stage.PhotoBoss: this.toast('Get a picture of Mr. Plimpton', YELLOW); break;
      case Stage.PostIt: this.toast('...what IS that? Get it online. Back to the laptop.', GREEN, 6); break;
      case Stage.Done: this.doneT = 0; break;
      default: break;
    }
  }

  objectiveText() {
    if (this.missionObjective) return this.missionObjective;
    switch (this.stage) {
      case Stage.CheckLaptop: return 'Check your laptop';
      case Stage.RockPaper: return 'Settle who mops: talk to Gus';
      case Stage.GrabMop: return 'You lost. Grab your mop';
      case Stage.CleanMess: return this.messCleaned >= this.messTotal && !this.gusGone ? "All clean. Go see what's keeping Gus"
        : `Clean up the mess by the Grinder  (${this.messCleaned}/${this.messTotal})`;
      case Stage.BackToCloset: return 'Head back to your closet';
      case Stage.FindCamera: return "Look behind the toilet in the restroom's end stall";
      case Stage.CraftCamera: return 'Fix the Polaroid (laptop: Craft)';
      case Stage.EquipCamera: return 'Equip the Polaroid (laptop: Gear)';
      case Stage.PhotoBoss: return 'Photograph Mr. Plimpton';
      case Stage.PostIt: return 'Post the photo (laptop: Post)';
      default: return 'The Underground is growing...';
    }
  }

  onMessCleaned() {
    this.messCleaned++;
    // done before the claw's got Gus: stay on the floor (the Underground call moves things on once he's gone)
    if (this.messCleaned >= this.messTotal && this.stage === Stage.CleanMess && this.gusGone) this.setStage(Stage.BackToCloset);
  }

  toast(text, color = [1, 1, 1], seconds = 4) {
    this.toasts.push({ text, time: seconds, color });
    if (this.toasts.length > 4) this.toasts.shift();
  }

  addItem(id, n = 1) {
    this.items[id] = (this.items[id] || 0) + n;
    this.changed++;
    audio.play2D('S_Pickup', 0.7);
    this.toast('+ ' + Story.itemName(id), [0.8, 1, 0.8], 3);
    if (id === 'Memo') {
      this.mail('(found in a vent)', 'PERSONNEL - LINE 3 - DO NOT CIRCULATE',
        'Monthly intake:\n  Product: 11,940 head\n  Personnel transfers to Line 3: 6\n\n' +
        'Transfers are to be processed with the product. Paperwork is to be processed with the transfers.\n\n' +
        'Reminder: staff who ask about transfers are themselves eligible for transfer.\n\n- Mgmt');
      this.toast("There's writing on it... (laptop: Inbox)", BLUE);
    }
    if (id === 'BustedPolaroid') {
      // what the Underground left behind the toilet, with a note taped to it
      this.mail('(a note taped to the camera)', 'POINT IT AT YOUR BOSS',
        "Tape it up. There's tape in your closet.\n\nThen point it at your boss. The lens doesn't lie. Their faces do.\n\n- M & P\n(down below)");
      this.toast("There's a note taped to it (laptop: Inbox)", BLUE);
      if (this.stage < Stage.CraftCamera) this.setStage(Stage.CraftCamera);
    }
    if (id === 'Mop') {
      this.owned.add(Tool.Mop);
      this.equip(Tool.Mop);
      if (this.stage <= Stage.GrabMop) this.setStage(Stage.CleanMess);
    }
  }

  hasMop() { return this.owned.has(Tool.Mop) || this.owned.has(Tool.MopDriver); }
  mopInHand() { return this.equipped === Tool.Mop || this.equipped === Tool.MopDriver; }

  equip(t) {
    if (t !== Tool.None && !this.owned.has(t)) return false;
    this.equipped = t;
    this.changed++;
    if (t === Tool.Polaroid && this.stage <= Stage.EquipCamera && this.stage >= Stage.CraftCamera) this.setStage(Stage.PhotoBoss);
    return true;
  }

  canCraft(i) {
    const r = this.recipes[i];
    if (!r) return false;
    if (r.needTool !== Tool.None && !this.owned.has(r.needTool)) return false;
    if (r.tool !== Tool.None && this.owned.has(r.tool)) return false;   // already have it
    return r.in.every((k) => (this.items[k] || 0) > 0);
  }

  craft(i) {
    if (!this.canCraft(i)) return false;
    const r = this.recipes[i];
    for (const k of r.in) this.items[k]--;
    this.items[r.out] = (this.items[r.out] || 0) + 1;
    if (r.tool !== Tool.None) {
      this.owned.add(r.tool);
      if (r.replaces && r.needTool !== Tool.None) {
        this.owned.delete(r.needTool);
        if (this.equipped === r.needTool) this.equipped = r.tool;
      }
    }
    this.changed++;
    this.toast('Crafted: ' + Story.itemName(r.out), [0.8, 1, 0.8], 3);
    audio.play2D('S_Pickup', 0.7, 1.3);
    if (r.tool === Tool.Polaroid && this.stage <= Stage.CraftCamera) this.setStage(Stage.EquipCamera);
    return true;
  }

  mail(from, subject, body) { this.inbox.unshift({ from, subject, body, read: false }); this.changed++; }
  unread() { return this.inbox.reduce((n, e) => n + (e.read ? 0 : 1), 0); }

  post(photo, caption) {
    const ph = this.photos[photo];
    if (!ph) return;
    this.posts.unshift({ photo, caption, age: 0, likes: 0 });
    ph.posted = true;
    this.changed++;
    if (ph.alien) {
      this.followerAccum += 3;
      if (this.stage === Stage.PostIt) this.setStage(Stage.Done);
    }
    this.toast('Posted to The Underground', [0.6, 1, 0.6]);
    audio.play2D('S_Sparkle', 0.6, 1.2);
  }
}
