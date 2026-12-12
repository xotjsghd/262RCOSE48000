// Name, picture and one-line blurb for each genre (same names as the engine's GENRE_LABELS).

export type GenreInfo = { name: string; background: string; blurb: string };

const genres = new Map<string, GenreInfo>([
  ["dungeon_adventure", { name: "던전 어드벤처", background: "bg_dungeon_gate", blurb: "별 조각이 숨은 미궁을 탐험해요" }],
  ["magic_shop", { name: "신비한 가게", background: "bg_shop_front", blurb: "이상한 손님들의 주문을 해결하고 별 조각을 받아요" }],
  ["school_mischief", { name: "학교 대소동", background: "bg_school_playground", blurb: "루트를 가방에 숨기고 학교에 가요" }],
]);

export function genreInfo(id: string): GenreInfo | undefined {
  return genres.get(id);
}
