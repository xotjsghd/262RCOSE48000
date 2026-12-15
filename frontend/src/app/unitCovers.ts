// Cover art for the unit cards on the map: a picture from the unit's comics, Pi and Root, props
// from its stories, and one worked example in math symbols (drawn by MathText). Story lessons
// show their comic's main prop instead of a plain book.

type Expression = "neutral" | "happy" | "surprised" | "confused";

export type UnitCover = {
  background: string;
  example: string;
  props: [string, string];
  hero: Expression;
  buddy: Expression;
  // Two units share the dungeon: "1부" and "2부" after the adventure's name tell them apart.
  part?: string;
};

const covers: Record<string, UnitCover> = {
  g5s1_frac_equiv: {
    background: "bg_shop_front",
    example: "6/8 = 3/4",
    props: ["🎂", "🍕"],
    hero: "happy",
    buddy: "happy",
  },
  g5s1_frac_add_sub: {
    background: "bg_dungeon_hall",
    example: "1/2 + 1/3 = 5/6",
    props: ["🧪", "⏳"],
    hero: "surprised",
    buddy: "surprised",
    part: "1부",
  },
  g5s2_frac_mul: {
    background: "bg_school_playground",
    example: "2/3 × 3/4 = 1/2",
    props: ["🎌", "🌱"],
    hero: "happy",
    buddy: "happy",
  },
  g6s1_frac_div: {
    background: "bg_potion_room",
    example: "3/4 ÷ 3 = 1/4",
    props: ["⚖️", "📦"],
    hero: "neutral",
    buddy: "happy",
    part: "2부",
  },
};

const storyProps: Record<string, string> = {
  "g5s1-equiv-001": "🗿",
  "g5s1-equiv-002": "🧚",
  "g5s1-dungeon-001": "🧪",
  "g5s1-dungeon-002": "⏳",
  "g5s2-mul-001": "🎌",
  "g5s2-mul-002": "🌱",
  "g6s1-div-001": "📦",
  "g6s1-div-002": "⚖️",
};

export function unitCover(unitId: string): UnitCover | undefined {
  return covers[unitId];
}

export function storyProp(episodeId: string | null): string | undefined {
  return episodeId ? storyProps[episodeId] : undefined;
}
