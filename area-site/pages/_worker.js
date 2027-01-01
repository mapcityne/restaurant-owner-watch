// store.k-apts.co.kr(Cloudflare Pages 'store-k-apts')로 온 요청을 그대로 gagejari-test Worker로 넘김.
// 도메인이 가비아에 있어 Worker에는 주소를 바로 붙일 수 없고 Pages에는 CNAME으로 붙일 수 있어서 이렇게 함.
export default { fetch: (req, env) => env.SITE.fetch(req) };
