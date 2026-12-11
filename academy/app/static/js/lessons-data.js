// Gộp nội dung 6 chương. Mỗi chương nằm trong js/lessons/chN.js.
import ch1 from './lessons/ch1.js';
import ch2 from './lessons/ch2.js';
import ch3 from './lessons/ch3.js';
import ch4 from './lessons/ch4.js';
import ch5 from './lessons/ch5.js';
import ch6 from './lessons/ch6.js';

export const CHAPTERS = [ch1, ch2, ch3, ch4, ch5, ch6];

export const ALL_LESSONS = CHAPTERS.flatMap((ch) =>
  ch.lessons.map((lesson) => ({ ...lesson, chapterId: ch.id, chapterTitle: ch.title })),
);

export function findLesson(id) {
  return ALL_LESSONS.find((lesson) => lesson.id === id) || null;
}
