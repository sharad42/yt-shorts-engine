import { z } from "zod";

export const EnvironmentSchema = z.enum([
  "fortress_battlements",
  "enemy_camp_shore",
  "war_room_tent",
  "river_fog_fleet",
  "boat_deck_closeup",
  "arrow_storm_volley",
  "sunrise_river_return",
  "stone_fortress_wall",
  "finance_hills",
  "java_sea_trapped",
  "enemy_patrol_strait",
  "minesweeper_aft_deck",
  "ship_bridge_interior",
  "jungle_cove_midnight",
  "camouflage_deck_montage",
  "hull_painting_closeup",
  "sunrise_volcanic_shore",
  "engine_canopy_hideout",
  "cockpit_pov_islands",
  "night_island_steaming",
  "australian_harbor_arrival",
]);
export type EnvironmentName = z.infer<typeof EnvironmentSchema>;

export const ActorRoleSchema = z.enum([
  "general",
  "soldier",
  "drummer",
  "enemy_general",
  "enemy_archer",
  "straw_dummy",
  "dutch_captain",
  "dutch_sailor",
  "japanese_pilot",
  "dockworker",
]);
export type ActorRole = z.infer<typeof ActorRoleSchema>;

export const MoodSchema = z.enum([
  "neutral",
  "shocked",
  "angry",
  "smug",
  "thinking",
  "celebrating",
]);
export type CharacterMood = z.infer<typeof MoodSchema>;

export const ActionSchema = z.enum([
  "idle_breathe",
  "walk",
  "run_flee",
  "command_point",
  "talk_gesticulate",
  "beat_drum",
  "draw_and_fire_bow",
  "panic_flail",
  "cheer_jump",
  "row_oar",
  "stand_still_dummy",
  "grip_railing",
  "captain_map_plan",
  "chop_axe",
  "carry_branch",
  "paint_hull",
  "pull_throttle",
  "crouch_freeze",
  "pilot_steer",
  "salute_cheer",
]);
export type ActorAction = z.infer<typeof ActionSchema>;

export const HeldPropSchema = z.enum([
  "none",
  "bow",
  "arrow",
  "drumstick_pair",
  "spear",
  "sword",
  "torch",
  "scroll",
  "cup",
  "axe",
  "rope_coil",
  "palm_branch",
  "paint_brush",
  "paint_bucket",
  "binoculars",
  "wrench",
  "lantern",
]);
export type HeldProp = z.infer<typeof HeldPropSchema>;

export const CrowdTypeSchema = z.enum([
  "enemy_soldiers",
  "enemy_archers",
  "straw_dummies",
  "friendly_soldiers",
  "war_boats",
  "dutch_sailors",
  "dockworkers",
]);
export type CrowdType = z.infer<typeof CrowdTypeSchema>;

export const FxTypeSchema = z.enum([
  "arrow_volley",
  "floating_fog",
  "water_ripples",
  "fire_embers",
  "drum_shockwaves",
  "impaled_arrows",
  "signal_flares",
  "searchlights",
  "ocean_spray",
  "falling_leaves",
]);
export type FxType = z.infer<typeof FxTypeSchema>;

export const Vec3Schema = z.tuple([z.number(), z.number(), z.number()]);
export type Vec3 = z.infer<typeof Vec3Schema>;

export const ActorSpecSchema = z.object({
  id: z.string().min(1),
  role: ActorRoleSchema,
  mood: MoodSchema,
  action: ActionSchema,
  startPos: Vec3Schema,
  endPos: Vec3Schema,
  rotationY: z.number(),
  scale: z.number().min(0.3).max(3.0).optional(),
  heldProp: HeldPropSchema.optional(),
  talking: z.boolean().optional(),
  impaledArrows: z.number().int().min(0).max(20).optional(),
});
export type ActorSpec = z.infer<typeof ActorSpecSchema>;

export const CrowdSpecSchema = z.object({
  id: z.string().min(1),
  type: CrowdTypeSchema,
  count: z.number().int().min(1).max(300),
  origin: Vec3Schema,
  spread: z.tuple([z.number().positive(), z.number().positive()]),
  facingY: z.number().optional(),
  impaledPerActor: z.number().int().min(0).max(12).optional(),
});
export type CrowdSpec = z.infer<typeof CrowdSpecSchema>;

export const FxSpecSchema = z.object({
  type: FxTypeSchema,
  intensity: z.number().min(0).max(3).optional(),
  count: z.number().int().min(1).max(300).optional(),
});
export type FxSpec = z.infer<typeof FxSpecSchema>;

export const SfxCueSchema = z.object({
  frameOffset: z.number().int().min(0),
  file: z.string().min(1),
  volume: z.number().min(0).max(1.5).optional(),
  durationFrames: z.number().int().min(6).max(240).optional(),
});
export type SfxCue = z.infer<typeof SfxCueSchema>;

export const ShotSchema = z
  .object({
    id: z.string().min(1),
    startFrame: z.number().int().min(0),
    endFrame: z.number().int().min(1),
    environment: EnvironmentSchema,
    lighting: z.object({
      skyTop: z.string().min(4),
      skyBottom: z.string().min(4),
      fogColor: z.string().min(4),
      fogDensity: z.number().min(0).max(0.25),
      moonVisible: z.boolean(),
      sunriseProgress: z.number().min(0).max(1).optional(),
    }),
    camera: z.object({
      from: Vec3Schema,
      to: Vec3Schema,
      lookAtFrom: Vec3Schema,
      lookAtTo: Vec3Schema,
      fov: z.number().min(22).max(85).optional(),
      shakeIntensity: z.number().min(0).max(1.5).optional(),
    }),
    actors: z.array(ActorSpecSchema).min(0).max(30),
    crowds: z.array(CrowdSpecSchema).optional(),
    fx: z.array(FxSpecSchema).optional(),
    sfx: z.array(SfxCueSchema).optional(),
    mediaClip: z.string().min(1).optional(),
    callout: z
      .object({
        text: z.string().min(1),
        subtext: z.string().optional(),
        color: z.enum(["gold", "emerald", "crimson"]).optional(),
      })
      .optional(),
  })
  .refine((s) => s.startFrame < s.endFrame, {
    message: "Shot startFrame must be strictly less than endFrame",
  });
export type SceneShot = z.infer<typeof ShotSchema>;

export const SceneSchema = z.object({
  fps: z.number().int().positive(),
  bgmTrack: z.string().min(1),
  bgmVolume: z.number().min(0).max(1).optional(),
  ambientBedTrack: z.string().min(1).optional(),
  ambientBedVolume: z.number().min(0).max(1).optional(),
  appendThumbnailFrames: z.boolean().optional(),
  thumbnailFile: z.string().min(1).optional(),
  shots: z.array(ShotSchema).min(1),
});
export type SceneData = z.infer<typeof SceneSchema>;

export const WordTimestampSchema = z.object({
  word: z.string().min(1),
  start: z.number().min(0),
  end: z.number().min(0),
  startFrame: z.number().int().min(0),
  endFrame: z.number().int().min(1),
});
export type WordTimestamp = z.infer<typeof WordTimestampSchema>;

export const CaptionsSchema = z.object({
  fps: z.number().int().positive(),
  durationSeconds: z.number().positive(),
  durationInFrames: z.number().int().positive(),
  words: z.array(WordTimestampSchema).min(1),
});
export type CaptionsData = z.infer<typeof CaptionsSchema>;
